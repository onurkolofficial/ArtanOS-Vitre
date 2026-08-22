/**
 * LinOS Settings (Control Center) Application Module
 */
class LinOSSettings {
  constructor(shell) {
    this.shell = shell;
    this.currentTab = 'home';
    this.searchQuery = '';
    this.btScanning = false;
    this.wifiScanning = false;

    // Multi-Monitor Display Configuration State
    this.displays = [
      {
        id: 'display-1',
        port: 'eDP-1',
        name: 'Dahili Ekran (Laptop)',
        num: 1,
        isPrimary: true,
        x: 50,
        y: 55,
        width: 165,
        height: 100,
        resolution: '1920x1080',
        refreshRate: '144 Hz',
        scale: '%100',
        orientation: 'landscape',
        brightness: 90,
        hdr: false,
        nightLight: false,
        colorProfile: 'sRGB IEC61966-2.1',
        availableResolutions: [
          { val: '1920x1080', label: '1920x1080 (16:9 - Önerilen)' },
          { val: '2560x1440', label: '2560x1440 (2K QHD)' },
          { val: '1600x900', label: '1600x900 (16:9)' },
          { val: '1366x768', label: '1366x768 (16:9)' },
          { val: '1280x720', label: '1280x720 (HD)' }
        ],
        availableRefreshRates: ['144 Hz', '120 Hz', '75 Hz', '60 Hz'],
        availableScales: ['%100 (Varsayılan)', '%125', '%150', '%175', '%200']
      },
      {
        id: 'display-2',
        port: 'HDMI-A-1',
        name: 'Harici Monitör (ASUS 27")',
        num: 2,
        isPrimary: false,
        x: 220,
        y: 60,
        width: 175,
        height: 90,
        resolution: '2560x1440',
        refreshRate: '165 Hz',
        scale: '%100',
        orientation: 'landscape',
        brightness: 85,
        hdr: true,
        nightLight: false,
        colorProfile: 'DCI-P3 Geniş Gamut',
        availableResolutions: [
          { val: '2560x1440', label: '2560x1440 (2K QHD - Önerilen)' },
          { val: '3840x2160', label: '3840x2160 (4K UHD)' },
          { val: '1920x1080', label: '1920x1080 (16:9)' },
          { val: '1680x1050', label: '1680x1050 (16:10)' },
          { val: '1280x720', label: '1280x720 (HD)' }
        ],
        availableRefreshRates: ['165 Hz', '144 Hz', '120 Hz', '75 Hz', '60 Hz'],
        availableScales: ['%100 (Varsayılan)', '%125', '%150', '%175', '%200']
      }
    ];
    this.selectedDisplayId = 'display-1';
    this.displayMode = 'extend';
    this.hasUnappliedDisplayChanges = false;
    this.nightLightTemp = 55;
    this.pipewireSampleRate = '48000 Hz (Stüdyo Kalitesi)';
    this.pipewireBuffer = '128 samples (2.6 ms)';
    this.spatialAudio = true;
    this.vuMeterActive = false;
  }

  render(container) {
    container.innerHTML = `
      <div class="settings-layout">
        <!-- Left Sidebar Navigation -->
        <div class="settings-sidebar">
          <div class="settings-nav-item ${this.currentTab === 'home' ? 'active' : ''}" data-tab="home">🏠 Giriş</div>
          <div class="settings-nav-item ${this.currentTab === 'network' ? 'active' : ''}" data-tab="network">📶 Ağ ve İnternet</div>
          <div class="settings-nav-item ${this.currentTab === 'bluetooth' ? 'active' : ''}" data-tab="bluetooth">🔷 Bluetooth</div>
          <div class="settings-nav-item ${this.currentTab === 'appearance' ? 'active' : ''}" data-tab="appearance">🎨 Görünüm & Tema</div>
          <div class="settings-nav-item ${this.currentTab === 'desktop' ? 'active' : ''}" data-tab="desktop">🎛️ Masaüstü & Panel</div>
          <div class="settings-nav-item ${this.currentTab === 'display' ? 'active' : ''}" data-tab="display">🖥️ Ekran & Çözünürlük</div>
          <div class="settings-nav-item ${this.currentTab === 'sound' ? 'active' : ''}" data-tab="sound">🔊 Ses & PipeWire</div>
          <div class="settings-nav-item ${this.currentTab === 'about' ? 'active' : ''}" data-tab="about">ℹ️ LinOS Hakkında</div>
        </div>

        <!-- Main Content Area with Full-Width Search Header -->
        <div class="settings-main-wrap">
          <div class="settings-top-header">
            <div class="settings-search-container">
              <input type="text" class="settings-search-input" id="settings-search-input" placeholder="🔍 Ayarlarda ara (Örn: Monitör, Çözünürlük, Hz, Wi-Fi, Bluetooth, Tema)..." value="${this.searchQuery}" />
            </div>
          </div>
          <div class="settings-content" id="settings-tab-content">
            <!-- Rendered dynamically -->
          </div>
        </div>
      </div>
    `;

    const searchInput = container.querySelector('#settings-search-input');
    const tabs = container.querySelectorAll('.settings-nav-item');

    tabs.forEach(tab => {
      tab.addEventListener('click', () => {
        tabs.forEach(t => t.classList.remove('active'));
        tab.classList.add('active');
        this.currentTab = tab.dataset.tab;
        if (searchInput) searchInput.value = '';
        this.searchQuery = '';
        this.renderTab(this.currentTab);
      });
    });

    if (searchInput) {
      searchInput.addEventListener('input', (e) => {
        this.searchQuery = e.target.value.trim();
        if (this.searchQuery) {
          tabs.forEach(t => t.classList.remove('active'));
          this.renderSearchResults(this.searchQuery);
        } else {
          this.selectTab(this.currentTab || 'home');
        }
      });
    }

    this.renderTab(this.currentTab || 'home');
  }

  selectTab(tabKey) {
    this.currentTab = tabKey;
    const tabs = document.querySelectorAll('.settings-nav-item');
    tabs.forEach(t => {
      t.classList.toggle('active', t.dataset.tab === tabKey);
    });
    this.renderTab(tabKey);
  }

  renderTab(tab) {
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
            <div style="font-size:11px;opacity:0.85;">Kernel 6.18.33-linos</div>
          </div>
        </div>

        <div class="settings-section-title" style="margin-top:14px;">Ayar Kategorileri</div>
        <div class="home-grid-nav">
          <div class="home-nav-card" onclick="linOS.selectSettingsTab('network')">
            <div class="home-nav-icon">📶</div>
            <div>
              <div class="home-nav-title">Ağ ve İnternet</div>
              <div class="home-nav-desc">Wi-Fi, Ethernet, VPN, Hotspot, Uçak Modu</div>
            </div>
          </div>
          <div class="home-nav-card" onclick="linOS.selectSettingsTab('bluetooth')">
            <div class="home-nav-icon">🔷</div>
            <div>
              <div class="home-nav-title">Bluetooth</div>
              <div class="home-nav-desc">Donanım algılandı, cihaz eşleştirme ve ses</div>
            </div>
          </div>
          <div class="home-nav-card" onclick="linOS.selectSettingsTab('appearance')">
            <div class="home-nav-icon">🎨</div>
            <div>
              <div class="home-nav-title">Görünüm & Tema</div>
              <div class="home-nav-desc">Karanlık mod, gölgeler, blur efekti, duvar kağıdı</div>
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
              <div class="home-nav-desc">Çoklu monitör düzeni, çözünürlük ve Hz frekansı</div>
            </div>
          </div>
          <div class="home-nav-card" onclick="linOS.selectSettingsTab('sound')">
            <div class="home-nav-icon">🔊</div>
            <div>
              <div class="home-nav-title">Ses & PipeWire</div>
              <div class="home-nav-desc">Hoparlör, mikrofon ve ses cihazları</div>
            </div>
          </div>
          <div class="home-nav-card" onclick="linOS.selectSettingsTab('about')">
            <div class="home-nav-icon">ℹ️</div>
            <div>
              <div class="home-nav-title">LinOS Hakkında</div>
              <div class="home-nav-desc">Sistem bilgileri, geliştirici Onur Kol, Türkiye</div>
            </div>
          </div>
        </div>
      `;
    } else if (tab === 'network') {
      const isWifiOn = this.shell.state.wifiEnabled;
      const isVpnOn = this.shell.state.vpnEnabled;
      const isHotspotOn = this.shell.state.hotspotEnabled;
      const isAirplaneOn = this.shell.state.airplaneMode;

      content.innerHTML = `
        <!-- Durum Özeti Banner -->
        <div class="settings-card" style="background:linear-gradient(135deg, rgba(59,130,246,0.14), rgba(37,99,235,0.06));border-color:rgba(59,130,246,0.3);padding:14px 16px;">
          <div style="display:flex;align-items:center;justify-content:space-between;">
            <div style="display:flex;align-items:center;gap:12px;">
              <div style="font-size:26px;">${isAirplaneOn ? '✈️' : (isWifiOn ? '📶' : '🚫')}</div>
              <div>
                <div style="font-size:14px;font-weight:700;color:var(--text-main);">
                  ${isAirplaneOn ? 'Uçak Modu Aktif' : (isWifiOn ? `Bağlı: ${this.shell.state.wifiSsid}` : 'İnternet Bağlantısı Yok')}
                </div>
                <div style="font-size:11.5px;color:var(--text-secondary);margin-top:2px;">
                  ${isAirplaneOn ? 'Tüm kablosuz iletişim devre dışı bırakıldı.' : (isWifiOn ? 'İnternet Erişimi Var • Wi-Fi 6 (5 GHz) • 866 Mbps' : 'Wi-Fi veya Ethernet ile bağlanın')}
                </div>
              </div>
            </div>
            ${isWifiOn && !isAirplaneOn ? '<span class="settings-badge badge-connected">Bağlantı Aktif</span>' : ''}
          </div>
        </div>

        <!-- 1. KABLOSUZ (Wi-Fi) -->
        <div class="settings-section-title" style="margin-top:8px;">Kablosuz Ağ (Wi-Fi)</div>
        <div class="settings-card">
          <div class="settings-row" id="row-toggle-wifi">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Wi-Fi</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Kablosuz ağları ara ve otomatik bağlan</div>
            </div>
            <div class="settings-toggle-switch ${isWifiOn ? 'active' : ''}" id="setting-toggle-wifi">
              <div class="settings-toggle-thumb"></div>
            </div>
          </div>

          ${isWifiOn ? `
            <div style="border-top:1px solid var(--surface-border);padding-top:10px;margin-top:6px;">
              <div style="font-size:11px;font-weight:700;color:var(--text-muted);text-transform:uppercase;margin-bottom:6px;">BAĞLI AĞ</div>
              <div class="settings-device-item" style="background:rgba(59,130,246,0.08);border-color:rgba(59,130,246,0.3);">
                <div class="settings-device-info">
                  <div class="settings-device-icon" style="color:var(--accent-primary);">📶</div>
                  <div>
                    <div class="settings-device-name">
                      <span>${this.shell.state.wifiSsid}</span>
                      <span class="settings-badge badge-connected">Bağlı</span>
                    </div>
                    <div class="settings-device-sub">Sinyal: %95 • 5 GHz • WPA3 Kişisel • 192.168.1.105</div>
                  </div>
                </div>
                <button class="settings-action-btn btn-danger" id="btn-wifi-disconnect">Bağlantıyı Kes</button>
              </div>

              <div style="display:flex;align-items:center;justify-content:space-between;margin-top:12px;margin-bottom:6px;">
                <div style="font-size:11px;font-weight:700;color:var(--text-muted);text-transform:uppercase;">KULLANILABİLİR AĞLAR</div>
                <button class="settings-action-btn" id="btn-wifi-refresh" style="font-size:10.5px;padding:3px 8px;">
                  ${this.wifiScanning ? '<span class="settings-spin">🔄</span> Taranıyor...' : '🔄 Yenile'}
                </button>
              </div>

              <div class="settings-device-list">
                <div class="settings-device-item">
                  <div class="settings-device-info">
                    <div class="settings-device-icon">📶</div>
                    <div>
                      <div class="settings-device-name">Ofis-Guest-5G</div>
                      <div class="settings-device-sub">Sinyal: %80 • WPA2 Korumalı</div>
                    </div>
                  </div>
                  <button class="settings-action-btn" onclick="linOS.showToast('Wi-Fi', 'Ofis-Guest-5G ağına bağlanılıyor...', '📶')">Bağlan</button>
                </div>

                <div class="settings-device-item">
                  <div class="settings-device-info">
                    <div class="settings-device-icon">📶</div>
                    <div>
                      <div class="settings-device-name">Fiber_Net_Home</div>
                      <div class="settings-device-sub">Sinyal: %65 • WPA3 Korumalı</div>
                    </div>
                  </div>
                  <button class="settings-action-btn" onclick="linOS.showToast('Wi-Fi', 'Fiber_Net_Home ağına bağlanılıyor...', '📶')">Bağlan</button>
                </div>

                <div class="settings-device-item">
                  <div class="settings-device-info">
                    <div class="settings-device-icon">🌐</div>
                    <div>
                      <div class="settings-device-name">TurkTelekom_WiFi_Free</div>
                      <div class="settings-device-sub">Sinyal: %45 • Açık Ağ</div>
                    </div>
                  </div>
                  <button class="settings-action-btn" onclick="linOS.showToast('Wi-Fi', 'TurkTelekom_WiFi_Free ağına bağlanılıyor...', '📶')">Bağlan</button>
                </div>
              </div>
            </div>
          ` : ''}
        </div>

        <!-- 2. ETHERNET (Kablolu) -->
        <div class="settings-section-title" style="margin-top:12px;">Kablolu Ağ (Ethernet)</div>
        <div class="settings-card">
          <div class="settings-device-item" style="border:none;padding:0;background:transparent;">
            <div class="settings-device-info">
              <div class="settings-device-icon">🔌</div>
              <div>
                <div class="settings-device-name">
                  <span>Ethernet (eth0 / Realtek PCIe GbE)</span>
                  <span class="settings-badge badge-connected">Bağlı</span>
                </div>
                <div class="settings-device-sub">1000 Mbps Full Duplex • MAC: 00:E0:4C:68:01:23 • IP: 192.168.1.110</div>
              </div>
            </div>
            <button class="settings-action-btn" onclick="linOS.showToast('Ethernet', 'Ethernet yapılandırması kontrol edildi.', '🔌')">Özellikler</button>
          </div>
        </div>

        <!-- 3. VPN (Sanal Özel Ağ) -->
        <div class="settings-section-title" style="margin-top:12px;">Sanal Özel Ağ (VPN)</div>
        <div class="settings-card">
          <div class="settings-row" id="row-toggle-vpn">
            <div>
              <div style="font-weight:600;color:var(--text-main);">VPN Bağlantısı</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">${isVpnOn ? 'Bağlandı: ' + this.shell.state.vpnName : 'Güvenli tünel kapalı'}</div>
            </div>
            <div class="settings-toggle-switch ${isVpnOn ? 'active' : ''}" id="setting-toggle-vpn">
              <div class="settings-toggle-thumb"></div>
            </div>
          </div>
          <div style="display:flex;justify-content:flex-end;margin-top:6px;">
            <button class="settings-action-btn" onclick="linOS.showToast('VPN', 'Yeni VPN profil sihirbazı başlatılıyor...', '🛡️')">+ VPN Profili Ekle</button>
          </div>
        </div>

        <!-- 4. MOBİL ETKİN NOKTA (Hotspot) -->
        <div class="settings-section-title" style="margin-top:12px;">Mobil Etkin Nokta (Hotspot)</div>
        <div class="settings-card">
          <div class="settings-row" id="row-toggle-hotspot">
            <div>
              <div style="font-weight:600;color:var(--text-main);">İnternet Paylaşımı</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Ağ Adı: ${this.shell.state.hotspotSsid} • 5 GHz • 0 Cihaz Bağlı</div>
            </div>
            <div class="settings-toggle-switch ${isHotspotOn ? 'active' : ''}" id="setting-toggle-hotspot">
              <div class="settings-toggle-thumb"></div>
            </div>
          </div>
        </div>

        <!-- 5. UÇAK MODU -->
        <div class="settings-section-title" style="margin-top:12px;">Uçak Modu</div>
        <div class="settings-card">
          <div class="settings-row" id="row-toggle-airplane">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Uçak Modu</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Wi-Fi, Bluetooth ve hücresel bağlantıları anında kapatır</div>
            </div>
            <div class="settings-toggle-switch ${isAirplaneOn ? 'active' : ''}" id="setting-toggle-airplane">
              <div class="settings-toggle-thumb"></div>
            </div>
          </div>
        </div>

        <!-- 6. BAĞLANTI & DONANIM BİLGİLERİ -->
        <div class="settings-section-title" style="margin-top:12px;">Gelişmiş Bağlantı Bilgileri</div>
        <div class="settings-card" style="font-size:12px;display:grid;grid-template-columns:repeat(2,1fr);gap:8px;">
          <div><b>IPv4 Adresi:</b> 192.168.1.105</div>
          <div><b>Alt Ağ Maskesi:</b> 255.255.255.0</div>
          <div><b>Ağ Geçidi:</b> 192.168.1.1</div>
          <div><b>DNS Sunucuları:</b> 1.1.1.1, 8.8.8.8</div>
          <div><b>Donanım Adaptörü:</b> Intel Wi-Fi 6 AX201 160MHz</div>
          <div><b>Kernel Sürücüsü:</b> iwlwifi (Debian Linux)</div>
        </div>
      `;

      content.querySelector('#row-toggle-wifi')?.addEventListener('click', () => {
        this.shell.setWifiEnabled(!this.shell.state.wifiEnabled);
        this.renderTab('network');
      });

      content.querySelector('#btn-wifi-disconnect')?.addEventListener('click', () => {
        this.shell.setWifiEnabled(false);
        this.renderTab('network');
      });

      content.querySelector('#btn-wifi-refresh')?.addEventListener('click', () => {
        this.wifiScanning = true;
        this.renderTab('network');
        setTimeout(() => {
          this.wifiScanning = false;
          this.renderTab('network');
          this.shell.showToast('Wi-Fi', 'Kullanılabilir ağlar güncellendi.', '📶');
        }, 800);
      });

      content.querySelector('#row-toggle-vpn')?.addEventListener('click', () => {
        this.shell.setVpnEnabled(!this.shell.state.vpnEnabled);
        this.renderTab('network');
      });

      content.querySelector('#row-toggle-hotspot')?.addEventListener('click', () => {
        this.shell.setHotspotEnabled(!this.shell.state.hotspotEnabled);
        this.renderTab('network');
      });

      content.querySelector('#row-toggle-airplane')?.addEventListener('click', () => {
        this.shell.setAirplaneMode(!this.shell.state.airplaneMode);
        this.renderTab('network');
      });

    } else if (tab === 'bluetooth') {
      const isBtOn = this.shell.state.bluetoothEnabled;

      content.innerHTML = `
        <!-- Donanım Durumu Banner -->
        <div class="settings-card" style="background:linear-gradient(135deg, rgba(37,99,235,0.12), rgba(99,102,241,0.06));border-color:rgba(59,130,246,0.3);padding:14px 16px;">
          <div style="display:flex;align-items:center;justify-content:space-between;">
            <div style="display:flex;align-items:center;gap:12px;">
              <div style="font-size:26px;">🔷</div>
              <div>
                <div style="font-size:14px;font-weight:700;color:var(--text-main);">
                  Intel Wireless Bluetooth 5.3
                </div>
                <div style="font-size:11.5px;color:var(--text-secondary);margin-top:2px;">
                  Cihaz Adı: <b>Onur-PC</b> • Donanım Algılandı & Aktif
                </div>
              </div>
            </div>
            <span class="settings-badge badge-connected">Donanım Hazır</span>
          </div>
        </div>

        <!-- 1. BLUETOOTH AÇ/KAPAT -->
        <div class="settings-section-title" style="margin-top:8px;">Bluetooth Durumu</div>
        <div class="settings-card">
          <div class="settings-row" id="row-toggle-bt">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Bluetooth</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">${isBtOn ? 'Açık • Diğer cihazlar tarafından bulunabilir' : 'Kapalı'}</div>
            </div>
            <div class="settings-toggle-switch ${isBtOn ? 'active' : ''}" id="setting-toggle-bt">
              <div class="settings-toggle-thumb"></div>
            </div>
          </div>
        </div>

        ${isBtOn ? `
          <!-- 2. CİHAZ ARAMA -->
          <div style="display:flex;align-items:center;justify-content:space-between;margin-top:12px;margin-bottom:6px;">
            <div class="settings-section-title" style="margin:0;">Eşleşmiş Cihazlar</div>
            <button class="settings-action-btn" id="btn-bt-scan">
              ${this.btScanning ? '<span class="settings-spin">🔍</span> Cihazlar Aranıyor...' : '🔍 Yeni Cihaz Ara'}
            </button>
          </div>

          <div class="settings-device-list">
            <!-- Cihaz 1: Kulaklık (Bağlı) -->
            <div class="settings-device-item" style="background:rgba(59,130,246,0.08);border-color:rgba(59,130,246,0.3);">
              <div class="settings-device-info">
                <div class="settings-device-icon" style="color:#60a5fa;">🎧</div>
                <div>
                  <div class="settings-device-name">
                    <span>Sony WH-1000XM5</span>
                    <span class="settings-badge badge-connected">Bağlı</span>
                  </div>
                  <div class="settings-device-sub">Ses Çıkışı / Mikrofon • Pil: %85 • LDAC Yüksek Kalite</div>
                </div>
              </div>
              <div style="display:flex;gap:6px;">
                <button class="settings-action-btn btn-danger" onclick="linOS.showToast('Bluetooth', 'Sony WH-1000XM5 bağlantısı kesildi.', '🔷')">Bağlantıyı Kes</button>
              </div>
            </div>

            <!-- Cihaz 2: Fare -->
            <div class="settings-device-item">
              <div class="settings-device-info">
                <div class="settings-device-icon">🖱️</div>
                <div>
                  <div class="settings-device-name">
                    <span>Logitech MX Master 3S</span>
                    <span class="settings-badge badge-paired">Eşleşti</span>
                  </div>
                  <div class="settings-device-sub">Giriş Aygıtı • Pil: %90 • BLE Bağlantısı</div>
                </div>
              </div>
              <button class="settings-action-btn" onclick="linOS.showToast('Bluetooth', 'Logitech MX Master 3S bağlandı.', '🖱️')">Bağlan</button>
            </div>

            <!-- Cihaz 3: Klavye -->
            <div class="settings-device-item">
              <div class="settings-device-info">
                <div class="settings-device-icon">⌨️</div>
                <div>
                  <div class="settings-device-name">
                    <span>Keychron K2 Wireless</span>
                    <span class="settings-badge badge-paired">Eşleşti</span>
                  </div>
                  <div class="settings-device-sub">Mekanik Klavye • Hazır</div>
                </div>
              </div>
              <button class="settings-action-btn" onclick="linOS.showToast('Bluetooth', 'Keychron K2 bağlandı.', '⌨️')">Bağlan</button>
            </div>
          </div>

          ${this.btScanning ? `
            <!-- Bulunan Cihazlar -->
            <div class="settings-section-title" style="margin-top:16px;">Yakındaki Bulunan Cihazlar</div>
            <div class="settings-device-list">
              <div class="settings-device-item">
                <div class="settings-device-info">
                  <div class="settings-device-icon">📱</div>
                  <div>
                    <div class="settings-device-name">Galaxy S24 Ultra</div>
                    <div class="settings-device-sub">Akıllı Telefon</div>
                  </div>
                </div>
                <button class="settings-action-btn" onclick="linOS.showToast('Bluetooth', 'Galaxy S24 Ultra ile eşleşme isteği gönderildi.', '📱')">Eşleştir</button>
              </div>

              <div class="settings-device-item">
                <div class="settings-device-info">
                  <div class="settings-device-icon">🎮</div>
                  <div>
                    <div class="settings-device-name">Xbox Wireless Controller</div>
                    <div class="settings-device-sub">Oyun Kolu</div>
                  </div>
                </div>
                <button class="settings-action-btn" onclick="linOS.showToast('Bluetooth', 'Xbox Controller ile eşleştirildi!', '🎮')">Eşleştir</button>
              </div>

              <div class="settings-device-item">
                <div class="settings-device-info">
                  <div class="settings-device-icon">🔊</div>
                  <div>
                    <div class="settings-device-name">JBL Flip 6</div>
                    <div class="settings-device-sub">Bluetooth Hoparlör</div>
                  </div>
                </div>
                <button class="settings-action-btn" onclick="linOS.showToast('Bluetooth', 'JBL Flip 6 ile eşleştirildi!', '🔊')">Eşleştir</button>
              </div>
            </div>
          ` : ''}

          <!-- Gelişmiş Bluetooth Bilgileri -->
          <div class="settings-section-title" style="margin-top:14px;">Bluetooth Özellikleri</div>
          <div class="settings-card" style="font-size:12px;display:grid;grid-template-columns:repeat(2,1fr);gap:8px;">
            <div><b>Adaptör MAC:</b> 04:7B:CB:88:99:AA</div>
            <div><b>Bluetooth Sürümü:</b> 5.3 (LMP 12)</div>
            <div><b>Profiller:</b> A2DP, AVRCP, HFP, HID, OBEX</div>
            <div><b>Linux Subsystem:</b> BlueZ 5.66 (Debian)</div>
          </div>
        ` : ''}
      `;

      content.querySelector('#row-toggle-bt')?.addEventListener('click', () => {
        this.shell.setBluetoothEnabled(!this.shell.state.bluetoothEnabled);
        this.renderTab('bluetooth');
      });

      content.querySelector('#btn-bt-scan')?.addEventListener('click', () => {
        this.btScanning = true;
        this.renderTab('bluetooth');
        setTimeout(() => {
          this.shell.showToast('Bluetooth', '3 yeni cihaz bulundu.', '🔷');
        }, 1200);
      });

    } else if (tab === 'appearance') {
      content.innerHTML = `
        <div class="settings-section-title">Tema Modu</div>
        <div class="settings-card">
          <div class="settings-row" id="row-toggle-theme">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Karanlık Mod</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Koyu renk teması.</div>
            </div>
            <div class="settings-toggle-switch ${this.shell.state.darkMode ? 'active' : ''}" id="setting-toggle-theme">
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
            <div class="settings-toggle-switch ${this.shell.state.blurEnabled ? 'active' : ''}" id="setting-toggle-blur">
              <div class="settings-toggle-thumb"></div>
            </div>
          </div>
        </div>

        <div class="settings-card" style="margin-top:8px;">
          <div class="settings-row" id="row-toggle-shadows">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Gölgeler</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Pencereler, bildirimler ve açılır menülerde derinlik gölgesi</div>
            </div>
            <div class="settings-toggle-switch ${this.shell.state.shadowsEnabled ? 'active' : ''}" id="setting-toggle-shadows">
              <div class="settings-toggle-thumb"></div>
            </div>
          </div>
        </div>

        <div class="settings-section-title" style="margin-top:12px;">Masaüstü Duvar Kağıdı</div>
        <div class="wallpaper-grid" id="wallpaper-picker-grid"></div>
      `;

      content.querySelector('#row-toggle-theme')?.addEventListener('click', () => {
        this.shell.toggleTheme();
        this.renderTab('appearance');
      });

      content.querySelector('#row-toggle-blur')?.addEventListener('click', () => {
        this.shell.setBlurEnabled(!this.shell.state.blurEnabled);
        this.renderTab('appearance');
      });

      content.querySelector('#row-toggle-shadows')?.addEventListener('click', () => {
        this.shell.setShadowsEnabled(!this.shell.state.shadowsEnabled);
        this.renderTab('appearance');
      });

      this.renderWallpaperSettings();
    } else if (tab === 'desktop') {
      const isFull = (this.shell.state.dockWidth === 'full');
      const isFit = (this.shell.state.dockWidth === 'fit');
      const isDouble = (this.shell.state.panelMode === 'double');

      content.innerHTML = `
        <!-- BÖLÜM 1: Panel Davranışı -->
        <div class="settings-section-title">Panel Davranışı</div>
        <div class="panel-mode-picker">
          <div class="mode-option-card ${this.shell.state.panelMode === 'bottom' ? 'selected' : ''}" id="mode-card-bottom">
            <div class="mode-option-title">
              <span>Alt Çubuk (Tek Panel)</span>
              <span>${this.shell.state.panelMode === 'bottom' ? '✓' : ''}</span>
            </div>
            <div class="mode-option-desc">
              LinOS menü butonu solda, açık uygulamalar ortada, saat ve durum sağda yer alır.
            </div>
          </div>

          <div class="mode-option-card ${isDouble ? 'selected' : ''}" id="mode-card-double">
            <div class="mode-option-title">
              <span>Alt ve Üst Çubuk (Çift Panel)</span>
              <span>${isDouble ? '✓' : ''}</span>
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
              <button class="settings-select-btn ${isFull ? 'active' : ''}" id="btn-dock-full">Tam Genişlik</button>
              <button class="settings-select-btn ${isFit ? 'active' : ''}" id="btn-dock-fit">İçerik</button>
            </div>
          </div>
        </div>

        <div class="settings-card" style="margin-top:8px;">
          <div class="settings-row" id="row-toggle-dock-floating">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Yüzen Alt Panel</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Devre dışı bırakıldığında alt panel ekranın alt ve yan kenarlarına yapışır</div>
            </div>
            <div class="settings-toggle-switch ${this.shell.state.dockFloating ? 'active' : ''}" id="setting-toggle-dock-floating">
              <div class="settings-toggle-thumb"></div>
            </div>
          </div>
        </div>

        <div class="settings-card ${!isFull ? 'disabled' : ''}" style="margin-top:8px;">
          <div class="settings-row" style="cursor:default;">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Kısayol Konumları</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Alt panel tam genişlikteyken ortadaki kısayolların konumu</div>
            </div>
            <div class="settings-btn-group">
              <button class="settings-select-btn ${this.shell.state.appAlign === 'left' ? 'active' : ''} ${!isFull ? 'disabled' : ''}" id="btn-align-left" ${!isFull ? 'disabled' : ''}>Sol</button>
              <button class="settings-select-btn ${this.shell.state.appAlign === 'center' ? 'active' : ''} ${!isFull ? 'disabled' : ''}" id="btn-align-center" ${!isFull ? 'disabled' : ''}>Orta</button>
              <button class="settings-select-btn ${this.shell.state.appAlign === 'right' ? 'active' : ''} ${!isFull ? 'disabled' : ''}" id="btn-align-right" ${!isFull ? 'disabled' : ''}>Sağ</button>
            </div>
          </div>
        </div>

        <div class="settings-card ${!isFit ? 'disabled' : ''}" style="margin-top:8px;">
          <div class="settings-row" style="cursor:default;">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Alt Panel Konumu</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Alt panel içerik genişliğindeyken panelin ekran üzerindeki yeri</div>
            </div>
            <div class="settings-btn-group">
              <button class="settings-select-btn ${this.shell.state.panelPos === 'left' ? 'active' : ''} ${!isFit ? 'disabled' : ''}" id="btn-pos-left" ${!isFit ? 'disabled' : ''}>Sol</button>
              <button class="settings-select-btn ${this.shell.state.panelPos === 'center' ? 'active' : ''} ${!isFit ? 'disabled' : ''}" id="btn-pos-center" ${!isFit ? 'disabled' : ''}>Orta</button>
              <button class="settings-select-btn ${this.shell.state.panelPos === 'right' ? 'active' : ''} ${!isFit ? 'disabled' : ''}" id="btn-pos-right" ${!isFit ? 'disabled' : ''}>Sağ</button>
            </div>
          </div>
        </div>

        <!-- BÖLÜM 3: Üst Panel -->
        <div class="settings-section-title" style="margin-top:16px;">Üst Panel</div>
        <div class="settings-card ${!isDouble ? 'disabled' : ''}">
          <div class="settings-row" id="row-toggle-top-floating" style="${!isDouble ? 'cursor:not-allowed;' : ''}">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Yüzen Üst Panel</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Devre dışı bırakıldığında üst panel ekranın üst ve yan kenarlarına tam yapışır</div>
            </div>
            <div class="settings-toggle-switch ${this.shell.state.topFloating ? 'active' : ''}" id="setting-toggle-top-floating">
              <div class="settings-toggle-thumb"></div>
            </div>
          </div>
        </div>
      `;

      content.querySelector('#mode-card-bottom')?.addEventListener('click', () => {
        this.shell.setPanelMode('bottom');
        this.renderTab('desktop');
      });

      content.querySelector('#mode-card-double')?.addEventListener('click', () => {
        this.shell.setPanelMode('double');
        this.renderTab('desktop');
      });

      content.querySelector('#btn-dock-full')?.addEventListener('click', () => {
        this.shell.setDockWidth('full');
        this.renderTab('desktop');
      });

      content.querySelector('#btn-dock-fit')?.addEventListener('click', () => {
        this.shell.setDockWidth('fit');
        this.renderTab('desktop');
      });

      content.querySelector('#row-toggle-dock-floating')?.addEventListener('click', () => {
        this.shell.setDockFloating(!this.shell.state.dockFloating);
        this.renderTab('desktop');
      });

      if (isDouble) {
        content.querySelector('#row-toggle-top-floating')?.addEventListener('click', () => {
          this.shell.setTopFloating(!this.shell.state.topFloating);
          this.renderTab('desktop');
        });
      }

      if (isFull) {
        content.querySelector('#btn-align-left')?.addEventListener('click', () => {
          this.shell.setAppAlign('left');
          this.renderTab('desktop');
        });

        content.querySelector('#btn-align-center')?.addEventListener('click', () => {
          this.shell.setAppAlign('center');
          this.renderTab('desktop');
        });

        content.querySelector('#btn-align-right')?.addEventListener('click', () => {
          this.shell.setAppAlign('right');
          this.renderTab('desktop');
        });
      }

      if (isFit) {
        content.querySelector('#btn-pos-left')?.addEventListener('click', () => {
          this.shell.setPanelPos('left');
          this.renderTab('desktop');
        });

        content.querySelector('#btn-pos-center')?.addEventListener('click', () => {
          this.shell.setPanelPos('center');
          this.renderTab('desktop');
        });

        content.querySelector('#btn-pos-right')?.addEventListener('click', () => {
          this.shell.setPanelPos('right');
          this.renderTab('desktop');
        });
      }
    } else if (tab === 'display') {
      const currentDisp = this.displays.find(d => d.id === this.selectedDisplayId) || this.displays[0];

      content.innerHTML = `
        <!-- Üst Başlık & Eylem Araç Çubuğu -->
        <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:6px;">
          <div>
            <div class="settings-section-title" style="margin:0;">Monitör Düzeni ve Yerleşimi</div>
            <div style="font-size:11.5px;color:var(--text-secondary);margin-top:2px;">
              Monitörlerin masaüstündeki gerçek yerleşimini değiştirmek için kutuları serbestçe sürükleyin.
            </div>
          </div>
          <div style="display:flex;align-items:center;gap:6px;">
            <button class="settings-action-btn" id="btn-display-detect" title="Ekranların numaralarını masaüstünde gösterir">
              🔍 Algıla
            </button>
            <button class="settings-action-btn" id="btn-display-align" title="Monitörleri otomatik yan yana yerleştirir">
              ✨ Yan Yana Hizala
            </button>
            <button class="settings-action-btn" id="btn-display-toggle-3rd" title="3. Harici Monitörü Ekle veya Çıkar">
              ${this.displays.length >= 3 ? '➖ 3. Ekranı Çıkar' : '➕ 3. Ekranı Ekle'}
            </button>
            <button class="settings-action-btn ${this.hasUnappliedDisplayChanges ? 'btn-primary' : ''}" id="btn-display-apply" style="${this.hasUnappliedDisplayChanges ? 'background:var(--accent-primary);color:#fff;border-color:var(--accent-primary);font-weight:700;' : 'opacity:0.85;'}">
              ✓ Uygula
            </button>
          </div>
        </div>

        <!-- Çoklu Monitör Düzenleme Alanı (Draggable Canvas - Matches User Screenshot) -->
        <div class="display-canvas-wrap">
          <div class="display-canvas" id="display-canvas-area">
            <div class="display-snap-guide display-snap-guide-x" id="snap-guide-x"></div>
            <div class="display-snap-guide display-snap-guide-y" id="snap-guide-y"></div>

            ${this.displays.map(disp => `
              <div class="display-block ${disp.id === this.selectedDisplayId ? 'selected' : ''}" 
                   id="disp-block-${disp.id}" 
                   data-id="${disp.id}"
                   style="left:${disp.x}px; top:${disp.y}px; width:${disp.width}px; height:${disp.height}px;">
                ${disp.num >= 2 ? '<div class="display-block-header-strip"></div>' : ''}
                ${disp.isPrimary ? '<span class="display-block-badge">Ana Ekran</span>' : ''}
                <div class="display-block-number">${disp.num}</div>
                <div class="display-block-label">${disp.name}</div>
                <div class="display-block-res">${disp.resolution} @ ${disp.refreshRate}</div>
              </div>
            `).join('')}
          </div>
        </div>

        <!-- Çoklu Ekran Modu Seçimi -->
        <div class="settings-section-title" style="margin-top:14px;">Çoklu Ekran Modu</div>
        <div class="settings-card">
          <div style="display:flex;align-items:center;justify-content:space-between;padding:4px 0;">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Ekranları Yönetme Biçimi</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Masaüstünün bağlı ekranlardaki çalışma şekli</div>
            </div>
            <select class="settings-select-dropdown" id="select-display-mode">
              <option value="extend" ${this.displayMode === 'extend' ? 'selected' : ''}>🖥️ Masaüstünü bu ekranlara genişlet (Önerilen)</option>
              <option value="duplicate" ${this.displayMode === 'duplicate' ? 'selected' : ''}>👥 Ekranları yinele (Ayna / Duplicate)</option>
              <option value="only1" ${this.displayMode === 'only1' ? 'selected' : ''}>1️⃣ Yalnızca 1 üzerinde göster</option>
              <option value="only2" ${this.displayMode === 'only2' ? 'selected' : ''}>2️⃣ Yalnızca 2 üzerinde göster</option>
            </select>
          </div>
        </div>

        <!-- Seçili Monitör Ayarları -->
        <div class="settings-section-title" style="margin-top:16px;">
          Seçili Monitör Ayarları: <b id="selected-display-title">[${currentDisp.num}] ${currentDisp.name} (${currentDisp.port})</b>
        </div>

        <!-- 1. Ana Ekran Seçeneği -->
        <div class="settings-card">
          <div class="settings-row" id="row-toggle-primary">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Birincil (Ana) Ekran Yap</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Masaüstü paneli ve varsayılan pencereler bu ekranda açılır</div>
            </div>
            <div class="settings-toggle-switch ${currentDisp.isPrimary ? 'active' : ''}" id="setting-toggle-primary">
              <div class="settings-toggle-thumb"></div>
            </div>
          </div>
        </div>

        <!-- 2. Ekran Yönlendirmesi (Orientation) & Çözünürlük -->
        <div class="settings-card" style="margin-top:8px;">
          <div style="display:flex;align-items:center;justify-content:space-between;padding:4px 0;">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Ekran Yönlendirmesi</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Yatay veya dikey ekran kullanım modu</div>
            </div>
            <select class="settings-select-dropdown" id="select-orientation">
              <option value="landscape" ${currentDisp.orientation === 'landscape' ? 'selected' : ''}>🔄 Yatay (Varsayılan)</option>
              <option value="portrait" ${currentDisp.orientation === 'portrait' ? 'selected' : ''}>🔄 Dikey (90° Döndürülmüş)</option>
              <option value="landscape-flipped" ${currentDisp.orientation === 'landscape-flipped' ? 'selected' : ''}>🔄 Yatay (Ters - 180°)</option>
              <option value="portrait-flipped" ${currentDisp.orientation === 'portrait-flipped' ? 'selected' : ''}>🔄 Dikey (Ters - 270°)</option>
            </select>
          </div>

          <div style="border-top:1px solid var(--surface-border);margin-top:10px;padding-top:10px;display:flex;align-items:center;justify-content:space-between;">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Ekran Çözünürlüğü</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Görüntü netliği ve piksel yoğunluğu</div>
            </div>
            <select class="settings-select-dropdown" id="select-resolution">
              ${currentDisp.availableResolutions.map(r => `
                <option value="${r.val}" ${r.val === currentDisp.resolution ? 'selected' : ''}>${r.label}</option>
              `).join('')}
            </select>
          </div>

          <div style="border-top:1px solid var(--surface-border);margin-top:10px;padding-top:10px;display:flex;align-items:center;justify-content:space-between;">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Ekran Yenileme Hızı (Frekans)</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Hareket akıcılığı ve kare hızı (Hz) • VRR Destekli</div>
            </div>
            <select class="settings-select-dropdown" id="select-refresh-rate">
              ${currentDisp.availableRefreshRates.map(hz => `
                <option value="${hz}" ${hz === currentDisp.refreshRate ? 'selected' : ''}>${hz}</option>
              `).join('')}
            </select>
          </div>

          <div style="border-top:1px solid var(--surface-border);margin-top:10px;padding-top:10px;display:flex;align-items:center;justify-content:space-between;">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Ekran Ölçekleme (DPI)</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Metin ve arayüz elemanlarının boyutu</div>
            </div>
            <select class="settings-select-dropdown" id="select-scale">
              ${currentDisp.availableScales.map(sc => `
                <option value="${sc}" ${sc.startsWith(currentDisp.scale) ? 'selected' : ''}>${sc}</option>
              `).join('')}
            </select>
          </div>
        </div>

        <!-- 3. Renk, Parlaklık ve Gece Işığı -->
        <div class="settings-section-title" style="margin-top:12px;">Parlaklık ve Renk Ayarları</div>
        <div class="settings-card">
          <div style="display:flex;align-items:center;justify-content:space-between;padding:4px 0;">
            <div style="min-width:180px;">
              <div style="font-weight:600;color:var(--text-main);">Monitör Parlaklığı</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Donanımsal arka aydınlatma seviyesi</div>
            </div>
            <div class="sound-slider-group" style="max-width:320px;">
              <span style="font-size:16px;">☀️</span>
              <input type="range" class="sound-range-slider" id="slider-disp-brightness" min="10" max="100" value="${currentDisp.brightness || 85}">
              <span class="sound-val-badge" id="disp-brightness-val">%${currentDisp.brightness || 85}</span>
            </div>
          </div>

          <div style="border-top:1px solid var(--surface-border);margin-top:10px;padding-top:10px;">
            <div class="settings-row" id="row-toggle-nightlight">
              <div>
                <div style="font-weight:600;color:var(--text-main);">Gece Işığı (Mavi Işık Filtresi)</div>
                <div style="font-size:11.5px;color:var(--text-secondary);">Göz yorgunluğunu azaltmak için sıcak renk tonları kullanır</div>
              </div>
              <div class="settings-toggle-switch ${currentDisp.nightLight ? 'active' : ''}" id="setting-toggle-nightlight">
                <div class="settings-toggle-thumb"></div>
              </div>
            </div>
            ${currentDisp.nightLight ? `
              <div style="display:flex;align-items:center;justify-content:space-between;margin-top:8px;padding-top:6px;">
                <div style="font-size:11.5px;color:var(--text-secondary);">Renk Sıcaklığı:</div>
                <div class="sound-slider-group" style="max-width:280px;">
                  <span style="font-size:14px;">🌙</span>
                  <input type="range" class="sound-range-slider" id="slider-night-temp" min="20" max="90" value="${this.nightLightTemp}">
                  <span class="sound-val-badge">${this.nightLightTemp * 50 + 2500}K</span>
                </div>
              </div>
            ` : ''}
          </div>

          <div style="border-top:1px solid var(--surface-border);margin-top:10px;padding-top:10px;" class="settings-row" id="row-toggle-hdr">
            <div>
              <div style="font-weight:600;color:var(--text-main);">HDR (Yüksek Dinamik Aralık)</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">10-bit derin renk ve yüksek kontrast desteği</div>
            </div>
            <div class="settings-toggle-switch ${currentDisp.hdr ? 'active' : ''}" id="setting-toggle-hdr">
              <div class="settings-toggle-thumb"></div>
            </div>
          </div>
        </div>

        <!-- 4. Donanım Bilgileri & Protokol -->
        <div class="settings-section-title" style="margin-top:12px;">Donanım Bilgileri & Wayland labwc</div>
        <div class="settings-card" style="font-size:12px;display:grid;grid-template-columns:repeat(2,1fr);gap:8px;">
          <div><b>Görüntü Sunucusu:</b> Wayland (labwc DRM)</div>
          <div><b>Fiziksel Port:</b> ${currentDisp.port}</div>
          <div><b>Renk Profili:</b> ${currentDisp.colorProfile || 'sRGB IEC61966-2.1'}</div>
          <div><b>VRR / FreeSync:</b> Destekleniyor (Aktif)</div>
        </div>
      `;

      // Event Listener: Algıla
      content.querySelector('#btn-display-detect')?.addEventListener('click', () => {
        this.identifyDisplays();
      });

      // Event Listener: Yan Yana Hizala
      content.querySelector('#btn-display-align')?.addEventListener('click', () => {
        let currentX = 40;
        this.displays.forEach((d) => {
          d.x = currentX;
          d.y = 55;
          currentX += d.width + 16;
        });
        this.hasUnappliedDisplayChanges = true;
        this.renderTab('display');
        this.shell.showToast('Ekran Düzeni', 'Monitörler yan yana otomatik hizalandı.', '🖥️');
      });

      // Event Listener: 3. Ekran Ekle/Çıkar Simülatörü
      content.querySelector('#btn-display-toggle-3rd')?.addEventListener('click', () => {
        if (this.displays.length >= 3) {
          this.displays.pop();
          this.selectedDisplayId = this.displays[0].id;
          this.shell.showToast('Ekran Kaldırıldı', '3. Harici Monitör bağlantısı kesildi.', '🖥️');
        } else {
          this.displays.push({
            id: 'display-3',
            port: 'DP-1',
            name: 'Harici TV / Projeksiyon (4K)',
            num: 3,
            isPrimary: false,
            x: 410,
            y: 50,
            width: 170,
            height: 96,
            resolution: '3840x2160',
            refreshRate: '60 Hz',
            scale: '%150',
            orientation: 'landscape',
            brightness: 90,
            hdr: true,
            nightLight: false,
            colorProfile: 'DCI-P3 Geniş Gamut',
            availableResolutions: [
              { val: '3840x2160', label: '3840x2160 (4K UHD - Önerilen)' },
              { val: '2560x1440', label: '2560x1440 (2K QHD)' },
              { val: '1920x1080', label: '1920x1080 (16:9)' }
            ],
            availableRefreshRates: ['60 Hz', '50 Hz', '30 Hz'],
            availableScales: ['%150 (Önerilen)', '%100', '%125', '%175', '%200']
          });
          this.shell.showToast('Yeni Ekran Bağlandı', 'DisplayPort-1 üzerinden 4K monitör algılandı.', '🖥️');
        }
        this.hasUnappliedDisplayChanges = true;
        this.renderTab('display');
      });

      // Event Listener: Uygula
      content.querySelector('#btn-display-apply')?.addEventListener('click', () => {
        this.hasUnappliedDisplayChanges = false;
        this.renderTab('display');
        this.shell.showToast('Ekran Yapılandırması', 'Ekran düzeni, yönlendirme ve çözünürlük uygulandı! (Wayland)', '✅');
      });

      // Event Listener: Çoklu Ekran Modu
      content.querySelector('#select-display-mode')?.addEventListener('change', (e) => {
        this.displayMode = e.target.value;
        this.hasUnappliedDisplayChanges = true;
        this.renderTab('display');
        this.shell.showToast('Çoklu Ekran Modu', e.target.options[e.target.selectedIndex].text, '🖥️');
      });

      // Event Listener: Primary Display Toggle
      content.querySelector('#row-toggle-primary')?.addEventListener('click', () => {
        this.displays.forEach(d => {
          d.isPrimary = (d.id === currentDisp.id);
        });
        this.hasUnappliedDisplayChanges = true;
        this.renderTab('display');
      });

      // Event Listener: Orientation Change
      content.querySelector('#select-orientation')?.addEventListener('change', (e) => {
        currentDisp.orientation = e.target.value;
        if (currentDisp.orientation.includes('portrait')) {
          currentDisp.width = 95;
          currentDisp.height = 150;
        } else {
          currentDisp.width = 165;
          currentDisp.height = 100;
        }
        this.hasUnappliedDisplayChanges = true;
        this.renderTab('display');
      });

      // Event Listener: Resolution Change
      content.querySelector('#select-resolution')?.addEventListener('change', (e) => {
        currentDisp.resolution = e.target.value;
        this.hasUnappliedDisplayChanges = true;
        this.renderTab('display');
      });

      // Event Listener: Refresh Rate Change
      content.querySelector('#select-refresh-rate')?.addEventListener('change', (e) => {
        currentDisp.refreshRate = e.target.value;
        this.hasUnappliedDisplayChanges = true;
        this.renderTab('display');
      });

      // Event Listener: Scale Change
      content.querySelector('#select-scale')?.addEventListener('change', (e) => {
        currentDisp.scale = e.target.value.split(' ')[0];
        this.hasUnappliedDisplayChanges = true;
        this.renderTab('display');
      });

      // Event Listener: Brightness Slider
      const brightSlider = content.querySelector('#slider-disp-brightness');
      if (brightSlider) {
        brightSlider.addEventListener('input', (e) => {
          currentDisp.brightness = parseInt(e.target.value);
          const badge = content.querySelector('#disp-brightness-val');
          if (badge) badge.textContent = `%${currentDisp.brightness}`;
          this.hasUnappliedDisplayChanges = true;
        });
      }

      // Event Listener: Night Light Toggle
      content.querySelector('#row-toggle-nightlight')?.addEventListener('click', () => {
        currentDisp.nightLight = !currentDisp.nightLight;
        this.renderTab('display');
      });

      // Event Listener: HDR Toggle
      content.querySelector('#row-toggle-hdr')?.addEventListener('click', () => {
        currentDisp.hdr = !currentDisp.hdr;
        this.renderTab('display');
      });

      // Setup Drag & Drop with Magnetic Snapping
      this.setupDisplayArrangementDrag(content);

    } else if (tab === 'sound') {
      const isMuted = this.shell.state.isMuted;
      const masterVol = this.shell.state.volume;
      const systemVol = this.shell.state.systemVolume || 80;
      const micVol = this.shell.state.micVolume || 80;
      const micMuted = this.shell.state.micMuted || false;
      const sounds = this.shell.state.systemSounds || {
        startup: true,
        notification: true,
        click: true,
        alert: true,
        trash: true,
        device: true
      };

      // Collect active applications for the app mixer
      const runningAppIds = [...new Set(this.shell.openWindows.map(w => w.appId))];
      const mixerAppIds = ['browser', 'media', 'terminal', 'store', 'sysmon'];
      runningAppIds.forEach(id => {
        if (!mixerAppIds.includes(id)) mixerAppIds.push(id);
      });

      content.innerHTML = `
        <!-- BÖLÜM 1: Çıkış ve Ana Ses Seviyesi -->
        <div class="settings-section-title">Ses Çıkışı ve Ana Ses Seviyesi</div>
        <div class="settings-card">
          <div style="display:flex;align-items:center;justify-content:space-between;padding:4px 0;">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Varsayılan Çıkış Aygıtı</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Masaüstü ve uygulamaların ses çalacağı aygıt</div>
            </div>
            <select class="settings-select-dropdown" id="select-output-device">
              <option value="speakers" selected>🔊 Hoparlör (Realtek ALC294 HD Audio)</option>
              <option value="headphones">🎧 Kulaklık (Sony WH-1000XM5 Bluetooth LDAC)</option>
              <option value="hdmi">🖥️ HDMI / DisplayPort Dijital Ses</option>
            </select>
          </div>

          <div style="border-top:1px solid var(--surface-border);margin-top:10px;padding-top:12px;">
            <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:8px;">
              <div>
                <div style="font-weight:600;color:var(--text-main);">Ana Ses Düzeyi</div>
                <div style="font-size:11.5px;color:var(--text-secondary);">Tüm sistem genelindeki ana hoparlör ses seviyesi</div>
              </div>
              <div style="display:flex;align-items:center;gap:6px;">
                <button class="settings-action-btn" id="btn-master-mute" style="font-size:11.5px;padding:4px 10px;">
                  ${isMuted ? '🔇 Sesi Aç' : '🔊 Sessize Al'}
                </button>
                <button class="settings-action-btn btn-primary" id="btn-master-test-sound" style="font-size:11.5px;padding:4px 10px;">
                  ▶ Ses Seviyesini Sına
                </button>
              </div>
            </div>
            <div class="sound-slider-group">
              <span style="font-size:18px;">${isMuted ? '🔇' : (masterVol > 50 ? '🔊' : '🔉')}</span>
              <input type="range" class="sound-range-slider" id="setting-master-volume" min="0" max="100" value="${isMuted ? 0 : masterVol}">
              <span class="sound-val-badge" id="setting-master-volume-val">%${isMuted ? 0 : masterVol}</span>
            </div>
          </div>

          <div style="border-top:1px solid var(--surface-border);margin-top:12px;padding-top:10px;display:flex;align-items:center;justify-content:space-between;">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Sol / Sağ Kanal Dengesi</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Hoparlör kanalları arasındaki ses dağılımı</div>
            </div>
            <div class="sound-slider-group" style="max-width:280px;">
              <span style="font-size:11px;font-weight:700;color:var(--text-muted);">SOL</span>
              <input type="range" class="sound-range-slider" id="setting-balance-slider" min="0" max="100" value="${this.shell.state.balance || 50}">
              <span style="font-size:11px;font-weight:700;color:var(--text-muted);">SAĞ</span>
            </div>
          </div>
        </div>

        <!-- BÖLÜM 2: Giriş ve Mikrofon -->
        <div class="settings-section-title" style="margin-top:16px;">Giriş Aygıtı ve Mikrofon</div>
        <div class="settings-card">
          <div style="display:flex;align-items:center;justify-content:space-between;padding:4px 0;">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Giriş Aygıtı (Mikrofon)</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Ses kaydı ve görüşmeler için mikrofon</div>
            </div>
            <select class="settings-select-dropdown" id="select-input-device">
              <option value="internal" selected>🎙️ Dahili Mikrofon Dizisi (Realtek Audio)</option>
              <option value="bt-mic">🎧 Sony WH-1000XM5 Mikrofon</option>
              <option value="usb-mic">🎤 USB Stüdyo Mikrofon (Shure MV7)</option>
            </select>
          </div>

          <div style="border-top:1px solid var(--surface-border);margin-top:10px;padding-top:12px;">
            <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:8px;">
              <div>
                <div style="font-weight:600;color:var(--text-main);">Mikrofon Giriş Seviyesi</div>
                <div style="font-size:11.5px;color:var(--text-secondary);">Mikrofon hassasiyeti ve kazanç ayarı</div>
              </div>
              <div style="display:flex;align-items:center;gap:6px;">
                <button class="settings-action-btn" id="btn-mic-mute" style="font-size:11.5px;padding:4px 10px;">
                  ${micMuted ? '🎙️ Mikrofonu Aç' : '🔇 Mikrofonu Sustur'}
                </button>
                <button class="settings-action-btn" id="btn-mic-test" style="font-size:11.5px;padding:4px 10px;">
                  🎙️ Mikrofonu Sına
                </button>
              </div>
            </div>
            <div class="sound-slider-group">
              <span style="font-size:18px;">${micMuted ? '🔇' : '🎙️'}</span>
              <input type="range" class="sound-range-slider" id="setting-mic-volume" min="0" max="100" value="${micMuted ? 0 : micVol}">
              <span class="sound-val-badge" id="setting-mic-volume-val">%${micMuted ? 0 : micVol}</span>
            </div>
          </div>

          <div style="border-top:1px solid var(--surface-border);margin-top:12px;padding-top:10px;">
            <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:6px;">
              <div style="font-size:11.5px;font-weight:600;color:var(--text-secondary);">Gerçek Zamanlı Giriş Düzeyi (VU-Meter):</div>
              <div style="font-size:10.5px;color:var(--text-muted);font-weight:600;">-48 dB ... 0 dB (Peak)</div>
            </div>
            <div class="vu-meter-bar-container" id="vu-meter-bar">
              <!-- Animated dynamically in JS -->
            </div>
          </div>
        </div>

        <!-- BÖLÜM 3: Sistem Sesleri -->
        <div class="settings-section-title" style="margin-top:16px;">Sistem Sesleri ve Bildirim Efektleri</div>
        <div class="settings-card">
          <div style="display:flex;align-items:center;justify-content:space-between;padding:4px 0;margin-bottom:8px;">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Sistem Sesleri Ana Seviyesi</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">LinOS bildirim, uyarı ve arayüz seslerinin seviyesi</div>
            </div>
            <div class="sound-slider-group" style="max-width:280px;">
              <span style="font-size:16px;">🔔</span>
              <input type="range" class="sound-range-slider" id="setting-system-volume" min="0" max="100" value="${systemVol}">
              <span class="sound-val-badge" id="setting-system-volume-val">%${systemVol}</span>
            </div>
          </div>

          <div class="system-sounds-list" style="margin-top:12px;border-top:1px solid var(--surface-border);padding-top:10px;">
            <div class="system-sound-row">
              <div style="display:flex;align-items:center;gap:10px;">
                <span style="font-size:18px;">🚀</span>
                <div>
                  <div style="font-weight:600;font-size:12.5px;color:var(--text-main);">LinOS Başlangıç Sesi</div>
                  <div style="font-size:11px;color:var(--text-secondary);">Oturum açıldığında karşılama akoru çalar</div>
                </div>
              </div>
              <div style="display:flex;align-items:center;gap:10px;">
                <button class="settings-action-btn" onclick="linOS.playSound('startup')" style="font-size:11px;padding:3px 8px;">▶ Sına</button>
                <div class="settings-toggle-switch ${sounds.startup ? 'active' : ''}" id="sound-toggle-startup">
                  <div class="settings-toggle-thumb"></div>
                </div>
              </div>
            </div>

            <div class="system-sound-row">
              <div style="display:flex;align-items:center;gap:10px;">
                <span style="font-size:18px;">🔔</span>
                <div>
                  <div style="font-weight:600;font-size:12.5px;color:var(--text-main);">Bildirim ve Mesaj Sesi</div>
                  <div style="font-size:11px;color:var(--text-secondary);">Yeni bildirim veya mesaj geldiğinde sesli uyarı verir</div>
                </div>
              </div>
              <div style="display:flex;align-items:center;gap:10px;">
                <button class="settings-action-btn" onclick="linOS.playSound('notification')" style="font-size:11px;padding:3px 8px;">▶ Sına</button>
                <div class="settings-toggle-switch ${sounds.notification ? 'active' : ''}" id="sound-toggle-notification">
                  <div class="settings-toggle-thumb"></div>
                </div>
              </div>
            </div>

            <div class="system-sound-row">
              <div style="display:flex;align-items:center;gap:10px;">
                <span style="font-size:18px;">🖱️</span>
                <div>
                  <div style="font-weight:600;font-size:12.5px;color:var(--text-main);">Pencere ve Buton Tıklama Sesleri</div>
                  <div style="font-size:11px;color:var(--text-secondary);">Menü açılışlarında ve düğme etkileşimlerinde geri bildirim</div>
                </div>
              </div>
              <div style="display:flex;align-items:center;gap:10px;">
                <button class="settings-action-btn" onclick="linOS.playSound('click')" style="font-size:11px;padding:3px 8px;">▶ Sına</button>
                <div class="settings-toggle-switch ${sounds.click ? 'active' : ''}" id="sound-toggle-click">
                  <div class="settings-toggle-thumb"></div>
                </div>
              </div>
            </div>

            <div class="system-sound-row">
              <div style="display:flex;align-items:center;gap:10px;">
                <span style="font-size:18px;">⚠️</span>
                <div>
                  <div style="font-weight:600;font-size:12.5px;color:var(--text-main);">Hata ve Kritik Uyarı Sesleri</div>
                  <div style="font-size:11px;color:var(--text-secondary);">Sistem uyarıları ve geçersiz işlem bildirimleri</div>
                </div>
              </div>
              <div style="display:flex;align-items:center;gap:10px;">
                <button class="settings-action-btn" onclick="linOS.playSound('alert')" style="font-size:11px;padding:3px 8px;">▶ Sına</button>
                <div class="settings-toggle-switch ${sounds.alert ? 'active' : ''}" id="sound-toggle-alert">
                  <div class="settings-toggle-thumb"></div>
                </div>
              </div>
            </div>

            <div class="system-sound-row">
              <div style="display:flex;align-items:center;gap:10px;">
                <span style="font-size:18px;">🗑️</span>
                <div>
                  <div style="font-weight:600;font-size:12.5px;color:var(--text-main);">Çöp Kutusu Boşaltma Sesi</div>
                  <div style="font-size:11px;color:var(--text-secondary);">Dosya silme ve çöp kutusu temizleme efekti</div>
                </div>
              </div>
              <div style="display:flex;align-items:center;gap:10px;">
                <button class="settings-action-btn" onclick="linOS.playSound('trash')" style="font-size:11px;padding:3px 8px;">▶ Sına</button>
                <div class="settings-toggle-switch ${sounds.trash ? 'active' : ''}" id="sound-toggle-trash">
                  <div class="settings-toggle-thumb"></div>
                </div>
              </div>
            </div>

            <div class="system-sound-row">
              <div style="display:flex;align-items:center;gap:10px;">
                <span style="font-size:18px;">🔌</span>
                <div>
                  <div style="font-weight:600;font-size:12.5px;color:var(--text-main);">Aygıt Bağlama / Çıkarma Sesi</div>
                  <div style="font-size:11px;color:var(--text-secondary);">USB veya Bluetooth cihaz bağlandığında ses çalar</div>
                </div>
              </div>
              <div style="display:flex;align-items:center;gap:10px;">
                <button class="settings-action-btn" onclick="linOS.playSound('device')" style="font-size:11px;padding:3px 8px;">▶ Sına</button>
                <div class="settings-toggle-switch ${sounds.device ? 'active' : ''}" id="sound-toggle-device">
                  <div class="settings-toggle-thumb"></div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- BÖLÜM 4: Aktif Uygulamaların Ses Seviyeleri (App Volume Mixer) -->
        <div style="display:flex;align-items:center;justify-content:space-between;margin-top:16px;margin-bottom:6px;">
          <div>
            <div class="settings-section-title" style="margin:0;">Aktif Uygulamaların Ses Seviyeleri (App Volume Mixer)</div>
            <div style="font-size:11.5px;color:var(--text-secondary);margin-top:2px;">
              Çalışan uygulamaların ve açık pencerelerin ses düzeylerini bağımsız olarak ayarlayın.
            </div>
          </div>
          <button class="settings-action-btn" id="btn-refresh-mixer" style="font-size:11px;padding:3px 9px;">
            🔄 Yenile
          </button>
        </div>

        <div class="app-mixer-list">
          ${mixerAppIds.map(appId => {
            const app = this.shell.apps.find(a => a.id === appId) || { name: appId, icon: '📱' };
            const appState = this.shell.state.appVolumes[appId] || { volume: 80, muted: false, isPlaying: false };
            const isPlaying = (appId === 'browser' || appState.isPlaying);

            return `
              <div class="app-mixer-card">
                <div class="app-mixer-header">
                  <div class="app-mixer-info">
                    <div class="app-mixer-icon">${app.icon}</div>
                    <div>
                      <div style="font-weight:700;font-size:13px;color:var(--text-main);">${app.name}</div>
                      <div style="font-size:11px;color:var(--text-secondary);margin-top:1px;">
                        ${appId === 'browser' ? 'YouTube / Web Ses Akışı' : (appId === 'media' ? 'Müzik ve Video Oynatıcı' : 'Sistem Süreci')}
                      </div>
                    </div>
                  </div>
                  <div style="display:flex;align-items:center;gap:8px;">
                    ${isPlaying ? '<span class="badge-playing">🎵 Ses Çalıyor</span>' : '<span class="badge-idle">💤 Beklemede</span>'}
                    <button class="settings-action-btn" onclick="linOS.playSound('app-${appId}')" style="font-size:11px;padding:3px 8px;" title="Uygulama ses düzeyini test et">
                      ▶ Sına
                    </button>
                  </div>
                </div>

                <div style="display:flex;align-items:center;justify-content:space-between;gap:14px;">
                  <div class="sound-slider-group">
                    <span style="font-size:16px;cursor:pointer;" id="app-mute-icon-${appId}">
                      ${appState.muted ? '🔇' : (appState.volume > 50 ? '🔊' : '🔉')}
                    </span>
                    <input type="range" class="sound-range-slider app-vol-slider" data-app="${appId}" min="0" max="100" value="${appState.muted ? 0 : appState.volume}">
                    <span class="sound-val-badge" id="app-vol-val-${appId}">%${appState.muted ? 0 : appState.volume}</span>
                  </div>
                  <button class="settings-action-btn ${appState.muted ? 'btn-danger' : ''}" id="btn-app-mute-${appId}" style="font-size:11px;padding:3px 9px;min-width:70px;">
                    ${appState.muted ? 'Sesi Aç' : 'Sessiz'}
                  </button>
                </div>
              </div>
            `;
          }).join('')}
        </div>

        <!-- BÖLÜM 5: PipeWire & Gelişmiş Ses Motoru -->
        <div class="settings-section-title" style="margin-top:16px;">PipeWire & WirePlumber Motoru</div>
        <div class="settings-card">
          <div style="display:flex;align-items:center;justify-content:space-between;padding:4px 0;">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Örnekleme Frekansı</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">PipeWire ana ses örnekleme hızı</div>
            </div>
            <select class="settings-select-dropdown" id="select-sample-rate">
              <option value="48000" ${this.pipewireSampleRate.includes('48000') ? 'selected' : ''}>48.000 Hz (Stüdyo Kalitesi - Önerilen)</option>
              <option value="96000" ${this.pipewireSampleRate.includes('96000') ? 'selected' : ''}>96.000 Hz (Hi-Res Yüksek Çözünürlük)</option>
              <option value="44100" ${this.pipewireSampleRate.includes('44100') ? 'selected' : ''}>44.100 Hz (Standart CD Kalitesi)</option>
            </select>
          </div>

          <div style="border-top:1px solid var(--surface-border);margin-top:10px;padding-top:10px;display:flex;align-items:center;justify-content:space-between;">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Tampon Boyutu (Buffer & Gecikme)</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Düşük gecikmeli pro-audio performans ayarı</div>
            </div>
            <select class="settings-select-dropdown" id="select-buffer-size">
              <option value="64">64 samples (1.3 ms - Ultra Düşük Gecikme)</option>
              <option value="128" selected>128 samples (2.6 ms - Dengeli Pro)</option>
              <option value="256">256 samples (5.3 ms)</option>
              <option value="512">512 samples (10.6 ms - Standart)</option>
            </select>
          </div>

          <div style="border-top:1px solid var(--surface-border);margin-top:10px;padding-top:10px;" class="settings-row" id="row-toggle-spatial">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Uzamsal 3D Ses (Spatial Audio)</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Kulaklıklar ve çok kanallı hoparlörler için çevreleyen 3D ses</div>
            </div>
            <div class="settings-toggle-switch ${this.spatialAudio ? 'active' : ''}" id="setting-toggle-spatial">
              <div class="settings-toggle-thumb"></div>
            </div>
          </div>

          <div style="border-top:1px solid var(--surface-border);margin-top:12px;padding-top:10px;display:flex;align-items:center;justify-content:space-between;">
            <div style="font-size:11.5px;color:var(--text-secondary);">
              PipeWire Servis Durumu: <b style="color:#34d399;">● pipewire.service (Active / Running)</b>
            </div>
            <button class="settings-action-btn" id="btn-restart-pipewire">
              🔄 PipeWire Yeniden Başlat
            </button>
          </div>
        </div>
      `;

      // Master Volume Slider
      const masterSlider = content.querySelector('#setting-master-volume');
      if (masterSlider) {
        masterSlider.addEventListener('input', (e) => {
          this.shell.setVolume(parseInt(e.target.value));
        });
      }

      // Master Mute Button
      content.querySelector('#btn-master-mute')?.addEventListener('click', () => {
        this.shell.toggleMute();
        this.renderTab('sound');
      });

      // Master Test Sound Button
      content.querySelector('#btn-master-test-sound')?.addEventListener('click', () => {
        this.shell.playSound('chime');
        this.shell.showToast('Ses Sınama', 'Ana ses çıkış akoru çalınıyor...', '🔊');
      });

      // Sol / Sağ Kanal Dengesi
      content.querySelector('#setting-balance-slider')?.addEventListener('input', (e) => {
        this.shell.state.balance = parseInt(e.target.value);
      });

      // Mic Volume Slider
      const micSlider = content.querySelector('#setting-mic-volume');
      if (micSlider) {
        micSlider.addEventListener('input', (e) => {
          this.shell.setMicVolume(parseInt(e.target.value));
        });
      }

      // Mic Mute Button
      content.querySelector('#btn-mic-mute')?.addEventListener('click', () => {
        this.shell.state.micMuted = !this.shell.state.micMuted;
        this.renderTab('sound');
        this.shell.showToast('Mikrofon', this.shell.state.micMuted ? 'Mikrofon susturuldu' : 'Mikrofon sesi açıldı', '🎙️');
      });

      // Mic Test Button
      content.querySelector('#btn-mic-test')?.addEventListener('click', () => {
        this.vuMeterActive = true;
        this.shell.playSound('chime');
        this.shell.showToast('Mikrofon Sınaması', 'Mikrofon giriş sinyali test ediliyor...', '🎙️');
        setTimeout(() => {
          this.vuMeterActive = false;
        }, 2200);
      });

      // System Sounds Volume Slider
      const sysSlider = content.querySelector('#setting-system-volume');
      if (sysSlider) {
        sysSlider.addEventListener('input', (e) => {
          this.shell.setSystemVolume(parseInt(e.target.value));
        });
      }

      // System Sound Event Toggles
      const toggleSoundEvent = (eventKey, toggleId) => {
        content.querySelector(toggleId)?.addEventListener('click', () => {
          if (!this.shell.state.systemSounds) this.shell.state.systemSounds = {};
          this.shell.state.systemSounds[eventKey] = !this.shell.state.systemSounds[eventKey];
          this.renderTab('sound');
        });
      };

      toggleSoundEvent('startup', '#sound-toggle-startup');
      toggleSoundEvent('notification', '#sound-toggle-notification');
      toggleSoundEvent('click', '#sound-toggle-click');
      toggleSoundEvent('alert', '#sound-toggle-alert');
      toggleSoundEvent('trash', '#sound-toggle-trash');
      toggleSoundEvent('device', '#sound-toggle-device');

      // App Volume Mixer Sliders & Buttons
      content.querySelectorAll('.app-vol-slider').forEach(slider => {
        slider.addEventListener('input', (e) => {
          const appId = e.target.dataset.app;
          const val = parseInt(e.target.value);
          this.shell.setAppVolume(appId, val);
          const badge = content.querySelector(`#app-vol-val-${appId}`);
          if (badge) badge.textContent = `%${val}`;
        });
      });

      mixerAppIds.forEach(appId => {
        content.querySelector(`#btn-app-mute-${appId}`)?.addEventListener('click', () => {
          this.shell.toggleAppMute(appId);
          this.renderTab('sound');
        });
      });

      content.querySelector('#btn-refresh-mixer')?.addEventListener('click', () => {
        this.renderTab('sound');
        this.shell.showToast('Ses Mikseri', 'Açık uygulamalar ve ses kanalları güncellendi.', '🎛️');
      });

      // Spatial Audio Toggle
      content.querySelector('#row-toggle-spatial')?.addEventListener('click', () => {
        this.spatialAudio = !this.spatialAudio;
        this.renderTab('sound');
        this.shell.showToast('Uzamsal Ses', this.spatialAudio ? '3D Spatial Surround aktif' : 'Standart stereo aktif', '🎧');
      });

      // Restart PipeWire
      content.querySelector('#btn-restart-pipewire')?.addEventListener('click', () => {
        this.shell.showToast('PipeWire', 'Ses sunucusu (PipeWire & WirePlumber) yeniden başlatıldı.', '🔄');
        this.shell.playSound('startup');
      });

      // Setup VU Meter animation
      this.setupVuMeter(content);

    } else if (tab === 'about') {
      content.innerHTML = `
        <div class="settings-section-title">LinOS Linux Hakkında</div>
        <div class="settings-card" style="display:flex;flex-direction:column;gap:12px;padding:16px;">
          <div style="display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid var(--surface-border);padding-bottom:12px;">
            <div>
              <div style="font-size:18px;font-weight:800;color:var(--accent-primary);display:flex;align-items:center;gap:6px;">
                <span>LinOS Linux 1.0 LTS</span>
              </div>
              <div style="font-size:12px;color:var(--text-secondary);margin-top:2px;">Debian Tabanlı Modern & Modüler Masaüstü İşletim Sistemi</div>
            </div>
            <div style="font-size:32px;">🔺</div>
          </div>

          <div style="display:grid;grid-template-columns:repeat(2, 1fr);gap:10px;margin-top:2px;">
            <div style="background:rgba(255,255,255,0.02);padding:10px 12px;border-radius:var(--radius-sm);border:1px solid var(--surface-border);">
              <div style="font-size:10.5px;color:var(--text-muted);text-transform:uppercase;font-weight:700;">GELİŞTİRİCİ</div>
              <div style="font-size:13px;font-weight:700;color:var(--text-main);margin-top:3px;">Onur Kol</div>
            </div>
            <div style="background:rgba(255,255,255,0.02);padding:10px 12px;border-radius:var(--radius-sm);border:1px solid var(--surface-border);">
              <div style="font-size:10.5px;color:var(--text-muted);text-transform:uppercase;font-weight:700;">GELİŞTİRİLEN ÜLKE</div>
              <div style="font-size:13px;font-weight:700;color:var(--text-main);margin-top:3px;">Türkiye 🇹🇷</div>
            </div>
            <div style="background:rgba(255,255,255,0.02);padding:10px 12px;border-radius:var(--radius-sm);border:1px solid var(--surface-border);">
              <div style="font-size:10.5px;color:var(--text-muted);text-transform:uppercase;font-weight:700;">TABAN DAĞITIM</div>
              <div style="font-size:12.5px;font-weight:600;color:var(--text-main);margin-top:3px;">Debian 12 (Bookworm) / 13 (Trixie)</div>
            </div>
            <div style="background:rgba(255,255,255,0.02);padding:10px 12px;border-radius:var(--radius-sm);border:1px solid var(--surface-border);">
              <div style="font-size:10.5px;color:var(--text-muted);text-transform:uppercase;font-weight:700;">GÖRÜNTÜ VE MASAÜSTÜ</div>
              <div style="font-size:12.5px;font-weight:600;color:var(--text-main);margin-top:3px;">Wayland (labwc) + LinOS Custom Shell</div>
            </div>
            <div style="background:rgba(255,255,255,0.02);padding:10px 12px;border-radius:var(--radius-sm);border:1px solid var(--surface-border);">
              <div style="font-size:10.5px;color:var(--text-muted);text-transform:uppercase;font-weight:700;">YAZILIM VE PAKETLER</div>
              <div style="font-size:12.5px;font-weight:600;color:var(--text-main);margin-top:3px;">Debian APT + LinOS Flatpak</div>
            </div>
            <div style="background:rgba(255,255,255,0.02);padding:10px 12px;border-radius:var(--radius-sm);border:1px solid var(--surface-border);">
              <div style="font-size:10.5px;color:var(--text-muted);text-transform:uppercase;font-weight:700;">LİSANS</div>
              <div style="font-size:12.5px;font-weight:600;color:var(--text-main);margin-top:3px;">GNU General Public License v3.0 (GPL-3.0)</div>
            </div>
          </div>
        </div>
      `;
    }
  }

  setupVuMeter(content) {
    const container = content.querySelector('#vu-meter-bar');
    if (!container) return;

    container.innerHTML = '';
    const segments = [];
    for (let i = 0; i < 18; i++) {
      const seg = document.createElement('div');
      seg.className = 'vu-segment';
      container.appendChild(seg);
      segments.push(seg);
    }

    if (this._vuInterval) clearInterval(this._vuInterval);

    this._vuInterval = setInterval(() => {
      if (!this.vuMeterActive && Math.random() > 0.45) {
        const activeCount = Math.floor(Math.random() * 4);
        segments.forEach((seg, idx) => {
          seg.className = 'vu-segment';
          if (idx < activeCount) {
            seg.classList.add(idx < 12 ? 'lit-green' : (idx < 15 ? 'lit-yellow' : 'lit-red'));
          }
        });
      } else if (this.vuMeterActive) {
        const activeCount = 6 + Math.floor(Math.random() * 11);
        segments.forEach((seg, idx) => {
          seg.className = 'vu-segment';
          if (idx < activeCount) {
            seg.classList.add(idx < 12 ? 'lit-green' : (idx < 15 ? 'lit-yellow' : 'lit-red'));
          }
        });
      } else {
        segments.forEach(seg => seg.className = 'vu-segment');
      }
    }, 90);
  }

  setupDisplayArrangementDrag(content) {
    const canvas = content.querySelector('#display-canvas-area');
    if (!canvas) return;

    const snapGuideX = content.querySelector('#snap-guide-x');
    const snapGuideY = content.querySelector('#snap-guide-y');

    this.displays.forEach(disp => {
      const el = canvas.querySelector(`#disp-block-${disp.id}`);
      if (!el) return;

      el.addEventListener('pointerdown', (e) => {
        if (e.button !== 0) return;
        e.preventDefault();

        this.selectedDisplayId = disp.id;
        this.displays.forEach(d => {
          const block = canvas.querySelector(`#disp-block-${d.id}`);
          if (block) block.classList.toggle('selected', d.id === disp.id);
        });

        // Update selected monitor title and options smoothly
        const titleEl = content.querySelector('#selected-display-title');
        if (titleEl) {
          titleEl.textContent = `[${disp.num}] ${disp.name} (${disp.port})`;
        }

        const rect = canvas.getBoundingClientRect();
        const startX = e.clientX;
        const startY = e.clientY;
        const initialX = disp.x;
        const initialY = disp.y;

        let hasMoved = false;

        const onPointerMove = (ev) => {
          const deltaX = ev.clientX - startX;
          const deltaY = ev.clientY - startY;

          if (Math.abs(deltaX) > 2 || Math.abs(deltaY) > 2) {
            hasMoved = true;
          }

          let rawX = Math.round(initialX + deltaX);
          let rawY = Math.round(initialY + deltaY);

          // Magnetic snapping against other displays
          let snappedX = rawX;
          let snappedY = rawY;
          let showSnapX = false;
          let showSnapY = false;
          let snapGuideXPos = 0;
          let snapGuideYPos = 0;

          const SNAP_THRESHOLD = 18;

          this.displays.forEach(other => {
            if (other.id === disp.id) return;

            // Snap right edge of current to left edge of other
            if (Math.abs((snappedX + disp.width) - other.x) < SNAP_THRESHOLD) {
              snappedX = other.x - disp.width;
              showSnapX = true;
              snapGuideXPos = other.x;
            }
            // Snap left edge of current to right edge of other
            else if (Math.abs(snappedX - (other.x + other.width)) < SNAP_THRESHOLD) {
              snappedX = other.x + other.width;
              showSnapX = true;
              snapGuideXPos = other.x + other.width;
            }

            // Snap top edges
            if (Math.abs(snappedY - other.y) < SNAP_THRESHOLD) {
              snappedY = other.y;
              showSnapY = true;
              snapGuideYPos = other.y;
            }
            // Snap bottom edges
            else if (Math.abs((snappedY + disp.height) - (other.y + other.height)) < SNAP_THRESHOLD) {
              snappedY = other.y + other.height - disp.height;
              showSnapY = true;
              snapGuideYPos = other.y + other.height;
            }
            // Snap centered Y
            else if (Math.abs((snappedY + disp.height / 2) - (other.y + other.height / 2)) < SNAP_THRESHOLD) {
              snappedY = Math.round(other.y + (other.height - disp.height) / 2);
              showSnapY = true;
              snapGuideYPos = Math.round(other.y + other.height / 2);
            }
          });

          // Guide line feedback
          if (snapGuideX) {
            if (showSnapX) {
              snapGuideX.style.left = `${snapGuideXPos}px`;
              snapGuideX.classList.add('active');
            } else {
              snapGuideX.classList.remove('active');
            }
          }

          if (snapGuideY) {
            if (showSnapY) {
              snapGuideY.style.top = `${snapGuideYPos}px`;
              snapGuideY.classList.add('active');
            } else {
              snapGuideY.classList.remove('active');
            }
          }

          // Constrain inside canvas
          const maxX = Math.max(0, rect.width - disp.width - 6);
          const maxY = Math.max(0, rect.height - disp.height - 6);

          disp.x = Math.max(6, Math.min(snappedX, maxX));
          disp.y = Math.max(6, Math.min(snappedY, maxY));

          el.style.left = `${disp.x}px`;
          el.style.top = `${disp.y}px`;
        };

        const onPointerUp = () => {
          document.removeEventListener('pointermove', onPointerMove);
          document.removeEventListener('pointerup', onPointerUp);

          if (snapGuideX) snapGuideX.classList.remove('active');
          if (snapGuideY) snapGuideY.classList.remove('active');

          if (hasMoved) {
            this.hasUnappliedDisplayChanges = true;
            this.renderTab('display');
          } else {
            this.renderTab('display');
          }
        };

        document.addEventListener('pointermove', onPointerMove);
        document.addEventListener('pointerup', onPointerUp);
      });
    });
  }

  identifyDisplays() {
    // Remove existing overlays if any
    document.querySelectorAll('.display-identify-overlay').forEach(el => el.remove());

    this.displays.forEach((disp, idx) => {
      const overlay = document.createElement('div');
      overlay.className = 'display-identify-overlay';
      overlay.style.top = '40px';
      overlay.style.left = `${40 + idx * 180}px`;
      overlay.innerHTML = `
        <div class="display-identify-overlay-number">${disp.num}</div>
        <div class="display-identify-overlay-port">${disp.port} (${disp.isPrimary ? 'Ana Ekran' : 'Harici'})</div>
      `;
      document.body.appendChild(overlay);

      setTimeout(() => {
        overlay.remove();
      }, 3000);
    });

    this.shell.showToast('Monitörler Algılandı', `${this.displays.length} Aktif Ekran: ${this.displays.map(d => `[${d.num}] ${d.port}`).join(', ')}`, '🖥️');
  }

  renderSearchResults(query) {
    const content = document.getElementById('settings-tab-content');
    if (!content) return;

    const q = query.toLowerCase();
    const searchableItems = [
      { tab: 'display', title: 'Çoklu Monitör Düzeni ve Yerleşimi', desc: 'Monitörleri sağa-sola serbest sürükleme, manyetik yapışma ve hizalama' },
      { tab: 'display', title: 'Çoklu Ekran Modu (Genişlet / Yinele)', desc: 'Masaüstünü genişlet, ekranları ayna/yinele veya tek ekranda göster' },
      { tab: 'display', title: 'Ekran Çözünürlüğü ve Frekans (Hz)', desc: '4K UHD, 2K QHD, 1920x1080, 165Hz / 144Hz yenileme hızı ayarı' },
      { tab: 'display', title: 'Ekran Yönlendirmesi (Yatay / Dikey)', desc: 'Ekranı 90°, 180° veya 270° döndürme ve portre modu' },
      { tab: 'display', title: 'Ekran Ölçekleme (DPI)', desc: '%100, %125, %150 arayüz ve metin ölçeklendirme' },
      { tab: 'display', title: 'Gece Işığı & Mavi Işık Filtresi', desc: 'Göz yorgunluğunu azaltan sıcak renk tonları ve renk sıcaklığı' },
      { tab: 'display', title: 'Birincil (Ana) Ekran Seçimi', desc: 'Masaüstü paneli ve varsayılan ekranı belirleme' },
      { tab: 'sound', title: 'Ana Ses Seviyesi ve Çıkış Aygıtı', desc: 'Hoparlör, kulaklık seçimi, ses seviyesi ve ses testi' },
      { tab: 'sound', title: 'Aktif Uygulamaların Ses Seviyeleri (App Mixer)', desc: 'Web tarayıcısı, medya oynatıcı ve çalışan uygulamaların ses mikseri' },
      { tab: 'sound', title: 'Sistem Sesleri ve Bildirim Efektleri', desc: 'Başlangıç sesi, bildirim tonu, tıklama ve hata seslerini yönetme' },
      { tab: 'sound', title: 'Giriş Aygıtı ve Mikrofon (VU-Meter)', desc: 'Mikrofon seviyesi, sessize alma ve canlı dB seviyesi göstergesi' },
      { tab: 'sound', title: 'PipeWire & Uzamsal Ses (Spatial Audio)', desc: '48kHz / 96kHz stüdyo örnekleme, düşük gecikme ve 3D surround' },
      { tab: 'network', title: 'Wi-Fi & Kablosuz Ağlar', desc: 'Kablosuz ağ aç/kapat, kullanılabilir Wi-Fi ağları ve bağlantı' },
      { tab: 'network', title: 'Ethernet (Kablolu Bağlantı)', desc: 'Kablolu ağ hızı, IP ve MAC adresi' },
      { tab: 'network', title: 'Sanal Özel Ağ (VPN)', desc: 'WireGuard / OpenVPN profilleri ve güvenli bağlantı' },
      { tab: 'network', title: 'Mobil Etkin Nokta (Hotspot)', desc: 'İnternet paylaşımı, parola ve 5 GHz Wi-Fi hotspot' },
      { tab: 'network', title: 'Uçak Modu', desc: 'Tüm kablosuz bağlantıları (Wi-Fi, Bluetooth) durdurma' },
      { tab: 'bluetooth', title: 'Bluetooth Cihazları & Eşleştirme', desc: 'Kulaklık, fare, klavye eşleştirme ve arama' },
      { tab: 'bluetooth', title: 'Bluetooth Aç / Kapat', desc: 'Bluetooth adaptör durumu ve görünürlük' },
      { tab: 'appearance', title: 'Karanlık Mod', desc: 'Koyu veya açık renk teması seçimi' },
      { tab: 'appearance', title: 'Şeffaflık ve Bulanıklık (Blur)', desc: 'Pencere ve panellerde cam/blur efekti' },
      { tab: 'appearance', title: 'Gölgeler', desc: 'Pencere, bildirim ve menü derinlik gölgesi efekti' },
      { tab: 'appearance', title: 'Duvar Kağıdı Seçimi', desc: 'Masaüstü arka plan resmini değiştirme' },
      { tab: 'desktop', title: 'Panel Modu (Panel Davranışı)', desc: 'Tek alt çubuk veya üst/alt çift çubuk seçimi' },
      { tab: 'desktop', title: 'Alt Çubuk Boyutu', desc: 'Alt panel genişlik boyutu ayarı' },
      { tab: 'desktop', title: 'Yüzen Alt Panel', desc: 'Alt panelin kenarlara yapışık veya yüzen olması' },
      { tab: 'desktop', title: 'Yüzen Üst Panel', desc: 'Üst panelin kenarlara yapışık veya yüzen olması' },
      { tab: 'about', title: 'Sistem Bilgileri ve Sürüm', desc: 'LinOS Linux 1.0 Debian sürüm detayları, geliştirici Onur Kol, Türkiye' }
    ];

    const results = searchableItems.filter(item =>
      item.title.toLowerCase().includes(q) || item.desc.toLowerCase().includes(q)
    );

    content.innerHTML = `
      <div class="settings-section-title">Arama Sonuçları: "${query}" (${results.length} sonuç)</div>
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
        this.searchQuery = '';
        this.selectTab(res.tab);
      });
      content.appendChild(card);
    });
  }

  renderWallpaperSettings() {
    const grid = document.getElementById('wallpaper-picker-grid');
    if (!grid) return;
    grid.innerHTML = '';

    this.shell.wallpapers.forEach(wp => {
      const thumb = document.createElement('div');
      thumb.className = `wallpaper-thumb ${wp === this.shell.currentWallpaper ? 'selected' : ''}`;
      thumb.innerHTML = `<img src="${this.shell.getWallpaperUrl(wp)}" alt="${wp}" />`;
      thumb.addEventListener('click', () => {
        this.shell.setWallpaper(wp);
      });
      grid.appendChild(thumb);
    });
  }
}
