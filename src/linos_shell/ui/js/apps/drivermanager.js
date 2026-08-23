/**
 * LinOS Sürücü Yöneticisi (Driver Manager) Application Module
 * - NVIDIA / AMD / Entegre-Hibrit GPU algılama
 * - Sürücü seçimi (Ubuntu "Ek Sürücüler" modeli), yükleme / kaldırma / güncelleme
 * - PRIME hibrit profil yönetimi (Performance / Hybrid / Integrated)
 * - Canlı işlem günlüğü, ilerleme çubuğu ve yeniden başlatma bandı
 */
class LinOSDriverManager {
  constructor(shell) {
    this.shell = shell;

    this.devices = [
      {
        id: 'gpu-nvidia',
        vendor: 'nvidia',
        vendorLabel: 'NVIDIA',
        icon: '🟢',
        model: 'GeForce RTX 4060 Laptop GPU',
        detail: 'PCIe 4.0 x16 · 8 GB GDDR6 · Harici (Discrete)',
        category: 'Harici',
        drivers: ['nvidia-driver-550', 'nvidia-driver-545', 'nvidia-driver-470', 'nouveau', 'none']
      },
      {
        id: 'gpu-amd',
        vendor: 'amd',
        vendorLabel: 'AMD',
        icon: '🔴',
        model: 'Radeon RX 7600M XT',
        detail: 'PCIe 4.0 x8 · 8 GB GDDR6 · Harici (Discrete)',
        category: 'Harici',
        drivers: ['mesa-amdgpu', 'amdgpu-pro', 'none']
      },
      {
        id: 'gpu-intel',
        vendor: 'intel',
        vendorLabel: 'Intel (Entegre)',
        icon: '🔵',
        model: 'Iris Xe Graphics (13. Nesil)',
        detail: 'Entegre (iGPU) · Paylaşımlı Sistem Belleği',
        category: 'Entegre / Hibrit',
        drivers: ['intel-media', 'i915-generic', 'none']
      }
    ];

    this.catalog = [
      { id: 'nvidia-driver-550', vendor: 'nvidia', name: 'nvidia-driver-550', label: 'NVIDIA Sürücü 550 (Önerilen)', version: '550.54.15', branch: 'Production Branch', type: 'proprietary', size: '312 MB', desc: 'En güncel kararlı özel (proprietary) sürücü. Oyun ve CUDA için önerilir.', hasUpdate: true, updateVersion: '550.90.07' },
      { id: 'nvidia-driver-545', vendor: 'nvidia', name: 'nvidia-driver-545', label: 'NVIDIA Sürücü 545', version: '545.29.06', branch: 'New Feature Branch', type: 'proprietary', size: '308 MB', desc: 'Yeni özellik dalı. Daha yeni çekirdek desteği içerir.' },
      { id: 'nvidia-driver-470', vendor: 'nvidia', name: 'nvidia-driver-470', label: 'NVIDIA Sürücü 470 (Legacy)', version: '470.239.06', branch: 'Legacy Branch', type: 'proprietary', size: '284 MB', desc: 'Eski nesil kartlar için uzun süreli destek sürücüsü.' },
      { id: 'nouveau', vendor: 'nvidia', name: 'nouveau', label: 'Nouveau (Açık Kaynak)', version: '1.0.17', branch: 'Open Source', type: 'open-source', size: '14 MB', desc: 'Topluluk tarafından geliştirilen açık kaynak NVIDIA sürücüsü. Düşük performans.' },
      { id: 'mesa-amdgpu', vendor: 'amd', name: 'mesa / amdgpu', label: 'Mesa AMDGPU (Açık Kaynak)', version: '24.0.2-1', branch: 'Open Source', type: 'open-source', size: '96 MB', desc: 'AMD için önerilen açık kaynak Mesa/AMDGPU sürücüsü. Vulkan ve OpenGL destekli.', hasUpdate: true, updateVersion: '24.0.5-1' },
      { id: 'amdgpu-pro', vendor: 'amd', name: 'amdgpu-pro', label: 'AMDGPU-PRO (Özel)', version: '23.40.1', branch: 'Pro / Enterprise', type: 'proprietary', size: '548 MB', desc: 'OpenCL ve profesyonel iş yükleri için özel AMD sürücüsü.' },
      { id: 'intel-media', vendor: 'intel', name: 'intel-media-va-driver', label: 'Intel Media Sürücüsü (iHD)', version: '24.1.5', branch: 'Open Source', type: 'open-source', size: '42 MB', desc: 'Intel entegre grafikler için VA-API donanımsal hızlandırma sürücüsü.' },
      { id: 'i915-generic', vendor: 'intel', name: 'i915 (genel)', label: 'i915 Genel Sürücü', version: '6.8.0', branch: 'Kernel', type: 'open-source', size: '8 MB', desc: 'Linux çekirdeği ile gelen genel i915 entegre grafik sürücüsü.' },
      { id: 'none', vendor: 'any', name: 'none', label: 'Bu aygıtı kullanma', version: '-', branch: 'Devre Dışı', type: 'none', size: '-', desc: 'Aygıt için hiçbir sürücü yükleme / aygıtı devre dışı bırak.' }
    ];

    this.state = this._loadState();
    this.pendingRestart = false;
    this.busy = false;
    this._logTimer = null;
  }

  _loadState() {
    const defaults = {
      selected: { 'gpu-nvidia': 'nvidia-driver-550', 'gpu-amd': 'mesa-amdgpu', 'gpu-intel': 'intel-media' },
      installed: { 'nvidia-driver-550': '550.54.15', 'mesa-amdgpu': '24.0.2-1', 'intel-media': '24.1.5' },
      applied: { 'gpu-nvidia': 'nvidia-driver-550', 'gpu-amd': 'mesa-amdgpu', 'gpu-intel': 'intel-media' },
      primeProfile: 'hybrid'
    };
    try {
      const saved = JSON.parse(localStorage.getItem('linos_drivermanager_state') || '{}');
      return {
        selected: Object.assign({}, defaults.selected, saved.selected),
        installed: Object.assign({}, defaults.installed, saved.installed),
        applied: Object.assign({}, defaults.applied, saved.applied),
        primeProfile: saved.primeProfile || defaults.primeProfile
      };
    } catch (e) {
      return defaults;
    }
  }

  _saveState() {
    try {
      localStorage.setItem('linos_drivermanager_state', JSON.stringify(this.state));
    } catch (e) {}
  }

  _driver(id) {
    return this.catalog.find((d) => d.id === id);
  }

  _device(id) {
    return this.devices.find((d) => d.id === id);
  }

  _hasHybrid() {
    const activeNvidia = this.state.applied['gpu-nvidia'] && this.state.applied['gpu-nvidia'] !== 'none';
    const activeIntel = this.state.applied['gpu-intel'] && this.state.applied['gpu-intel'] !== 'none';
    return activeNvidia && activeIntel;
  }

  // ---- Rendering -----------------------------------------------------------
  render(container) {
    container.innerHTML = `
      <div class="dm-app">
        <div class="dm-restart-banner" id="dm-restart-banner" style="display:none;">
          <span class="dm-restart-icon">⚠️</span>
          <span class="dm-restart-text">Değişikliklerin etkinleşmesi için sistemi yeniden başlatmanız gerekiyor.</span>
          <button type="button" class="dm-btn dm-btn-primary" id="dm-restart-now">Yeniden Başlat</button>
          <button type="button" class="dm-restart-dismiss" id="dm-restart-dismiss" title="Yoksay">✕</button>
        </div>

        <div class="dm-header">
          <div class="dm-header-left">
            <div class="dm-header-icon">🎛️</div>
            <div>
              <div class="dm-header-title">Sürücü Yöneticisi</div>
              <div class="dm-header-sub" id="dm-header-sub"></div>
            </div>
          </div>
          <div class="dm-header-actions">
            <button type="button" class="dm-btn" id="dm-rescan">🔍 Yeniden Tara</button>
            <button type="button" class="dm-btn" id="dm-check-updates">⬆ Güncellemeleri Denetle</button>
          </div>
        </div>

        <div class="dm-body">
          <div class="dm-main" id="dm-main"></div>
          <aside class="dm-log-panel">
            <div class="dm-log-header">
              <span>İşlem Günlüğü</span>
              <button type="button" class="dm-log-clear" id="dm-log-clear" title="Günlüğü Temizle">🗑</button>
            </div>
            <div class="dm-progress-wrap" id="dm-progress-wrap" style="display:none;">
              <div class="dm-progress-bar"><div class="dm-progress-fill" id="dm-progress-fill"></div></div>
              <div class="dm-progress-label" id="dm-progress-label">Hazırlanıyor…</div>
            </div>
            <div class="dm-log" id="dm-log"></div>
          </aside>
        </div>

        <div class="dm-footer">
          <span class="dm-footer-note" id="dm-footer-note"></span>
          <button type="button" class="dm-btn dm-btn-primary" id="dm-apply" disabled>Değişiklikleri Uygula</button>
        </div>
      </div>
    `;

    this.elApp = container.querySelector('.dm-app');
    this.elMain = container.querySelector('#dm-main');
    this.elLog = container.querySelector('#dm-log');
    this.elLogClear = container.querySelector('#dm-log-clear');
    this.elProgressWrap = container.querySelector('#dm-progress-wrap');
    this.elProgressFill = container.querySelector('#dm-progress-fill');
    this.elProgressLabel = container.querySelector('#dm-progress-label');
    this.elApply = container.querySelector('#dm-apply');
    this.elFooterNote = container.querySelector('#dm-footer-note');
    this.elBanner = container.querySelector('#dm-restart-banner');
    this.elHeaderSub = container.querySelector('#dm-header-sub');

    container.querySelector('#dm-rescan').addEventListener('click', () => this._rescan());
    container.querySelector('#dm-check-updates').addEventListener('click', () => this._checkUpdates());
    this.elApply.addEventListener('click', () => this._applyChanges());
    this.elLogClear.addEventListener('click', () => { this.elLog.innerHTML = ''; });
    container.querySelector('#dm-restart-now').addEventListener('click', () => this._restartNow());
    container.querySelector('#dm-restart-dismiss').addEventListener('click', () => { this.elBanner.style.display = 'none'; });

    this._log('LinOS Sürücü Yöneticisi başlatıldı.', 'info');
    this._log('PCI aygıtları taranıyor (lspci)…', 'cmd');
    this._renderDevices();
    this._log(`${this.devices.length} grafik aygıtı algılandı.`, 'ok');
    this._updateApplyState();
  }

  _renderDevices() {
    const activeCount = this.devices.filter((d) => this.state.applied[d.id] !== 'none').length;
    this.elHeaderSub.textContent = `${this.devices.length} aygıt algılandı · ${activeCount} etkin sürücü`;

    let html = '';
    this.devices.forEach((dev) => {
      html += this._deviceCard(dev);
    });
    if (this._hasHybrid()) {
      html += this._primeCard();
    }
    this.elMain.innerHTML = html;
    this._bindDeviceEvents();
  }

  _deviceCard(dev) {
    const appliedId = this.state.applied[dev.id];
    const applied = this._driver(appliedId);
    const activeLabel = appliedId === 'none' ? 'Devre dışı' : `${applied.name} · ${this.state.installed[appliedId] || applied.version}`;

    let rows = '';
    dev.drivers.forEach((id) => {
      const d = this._driver(id);
      const selected = this.state.selected[dev.id] === id;
      const isApplied = appliedId === id;
      const installedVer = this.state.installed[id];
      rows += `
        <label class="dm-driver-row ${selected ? 'selected' : ''} ${isApplied ? 'applied' : ''}">
          <input type="radio" name="dm-radio-${dev.id}" value="${id}" ${selected ? 'checked' : ''} />
          <div class="dm-driver-info">
            <div class="dm-driver-line">
              <span class="dm-driver-label">${d.label}</span>
              <span class="dm-badge dm-badge-${d.type}">${this._typeLabel(d.type)}</span>
              ${isApplied ? '<span class="dm-badge dm-badge-active">Etkin</span>' : ''}
            </div>
            <div class="dm-driver-meta">${d.branch} · v${d.version} · ${d.size}${installedVer && d.hasUpdate ? ' · <b class="dm-update-hint">Güncelleme var: v' + d.updateVersion + '</b>' : ''}</div>
            <div class="dm-driver-desc">${d.desc}</div>
          </div>
        </label>
      `;
    });

    return `
      <div class="dm-device-card">
        <div class="dm-device-head">
          <div class="dm-device-icon">${dev.icon}</div>
          <div class="dm-device-titles">
            <div class="dm-device-model">${dev.model}</div>
            <div class="dm-device-detail">${dev.detail}</div>
          </div>
          <div class="dm-device-status">
            <span class="dm-badge dm-badge-${appliedId === 'none' ? 'none' : 'active'}">${dev.category}</span>
            <div class="dm-device-active">${activeLabel}</div>
          </div>
        </div>
        <div class="dm-driver-list">${rows}</div>
      </div>
    `;
  }

  _primeCard() {
    const profiles = [
      { id: 'performance', icon: '🚀', label: 'Performance', desc: 'Yalnızca harici NVIDIA GPU kullanılır. Maksimum oyun performansı.' },
      { id: 'hybrid', icon: '🔀', label: 'Hybrid (PRIME)', desc: 'Entegre + harici GPU birlikte çalışır. Pil ömrü ve performans dengesi.' },
      { id: 'integrated', icon: '🔋', label: 'Integrated', desc: 'Yalnızca entegre Intel GPU kullanılır. Maksimum pil ömrü.' }
    ];
    let rows = '';
    profiles.forEach((p) => {
      const active = this.state.primeProfile === p.id;
      rows += `
        <label class="dm-driver-row prime ${active ? 'applied' : ''}">
          <input type="radio" name="dm-prime" value="${p.id}" ${active ? 'checked' : ''} />
          <div class="dm-driver-info">
            <div class="dm-driver-line">
              <span class="dm-driver-label">${p.icon} ${p.label}</span>
              ${active ? '<span class="dm-badge dm-badge-active">Seçili</span>' : ''}
            </div>
            <div class="dm-driver-desc">${p.desc}</div>
          </div>
        </label>
      `;
    });
    return `
      <div class="dm-device-card">
        <div class="dm-device-head">
          <div class="dm-device-icon">🔀</div>
          <div class="dm-device-titles">
            <div class="dm-device-model">PRIME Hibrit Grafik Modu</div>
            <div class="dm-device-detail">NVIDIA Optimus · Entegre + Harici GPU profili</div>
          </div>
        </div>
        <div class="dm-driver-list">${rows}</div>
      </div>
    `;
  }

  _bindDeviceEvents() {
    this.devices.forEach((dev) => {
      const radios = this.elMain.querySelectorAll(`input[name="dm-radio-${dev.id}"]`);
      radios.forEach((r) => {
        r.addEventListener('change', () => {
          this.state.selected[dev.id] = r.value;
          this._saveState();
          this._renderDevices();
          this._updateApplyState();
        });
      });
    });
    const primeRadios = this.elMain.querySelectorAll('input[name="dm-prime"]');
    primeRadios.forEach((r) => {
      r.addEventListener('change', () => {
        this.state.primeProfile = r.value;
        this._saveState();
        this._renderDevices();
        this._updateApplyState();
      });
    });
  }

  _typeLabel(type) {
    switch (type) {
      case 'proprietary': return 'Özel (Kapalı)';
      case 'open-source': return 'Açık Kaynak';
      case 'none': return 'Devre Dışı';
      default: return type;
    }
  }

  _updateApplyState() {
    const changes = this._collectChanges();
    const hasChanges = changes.length > 0;
    this.elApply.disabled = !hasChanges || this.busy;
    this.elFooterNote.textContent = hasChanges
      ? `${changes.length} bekleyen değişiklik var.`
      : 'Sistem güncel. Bekleyen değişiklik yok.';
  }

  _collectChanges() {
    const changes = [];
    this.devices.forEach((dev) => {
      const sel = this.state.selected[dev.id];
      const applied = this.state.applied[dev.id];
      if (sel !== applied) {
        changes.push({ deviceId: dev.id, from: applied, to: sel });
      }
    });
    return changes;
  }

  // ---- Actions -------------------------------------------------------------
  _rescan() {
    if (this.busy) return;
    this._log('Donanım yeniden taranıyor: lspci | grep -E "VGA|3D|Display"', 'cmd');
    this._progressStart('Aygıtlar taranıyor…');
    this._runSequence([
      ['0000:01:00.0 VGA compatible controller: NVIDIA GeForce RTX 4060', 'out'],
      ['0000:06:00.0 VGA compatible controller: Advanced Micro Devices (AMD) Radeon', 'out'],
      ['0000:00:02.0 VGA compatible controller: Intel Iris Xe Graphics', 'out']
    ], () => {
      this._progressDone();
      this._log(`${this.devices.length} grafik aygıtı yeniden algılandı.`, 'ok');
      this._renderDevices();
      if (this.shell && this.shell.showToast) this.shell.showToast('Sürücü Yöneticisi', 'Donanım yeniden tarandı', '🔍');
    });
  }

  _checkUpdates() {
    if (this.busy) return;
    this._log('Güncellemeler denetleniyor: apt update && apt list --upgradable', 'cmd');
    this._progressStart('Depolar denetleniyor…');
    const upgradable = this.catalog.filter((d) => d.hasUpdate && this.state.installed[d.id]);
    this._runSequence([
      ['Paket listeleri okunuyor... Bitti', 'out'],
      ['Bağımlılık ağacı oluşturuluyor... Bitti', 'out']
    ], () => {
      this._progressDone();
      if (upgradable.length > 0) {
        upgradable.forEach((d) => this._log(`Güncellenebilir: ${d.name} ${this.state.installed[d.id]} → ${d.updateVersion}`, 'warn'));
        this._log(`${upgradable.length} sürücü güncellemesi bulundu.`, 'warn');
        if (this.shell && this.shell.showToast) this.shell.showToast('Güncelleme Var', `${upgradable.length} sürücü güncellemesi bulundu`, '⬆');
      } else {
        this._log('Tüm sürücüler güncel.', 'ok');
        if (this.shell && this.shell.showToast) this.shell.showToast('Sürücü Yöneticisi', 'Tüm sürücüler güncel', '✅');
      }
    });
  }

  _applyChanges() {
    if (this.busy) return;
    const changes = this._collectChanges();
    if (changes.length === 0) return;

    this.busy = true;
    this._updateApplyState();
    this._progressStart('Değişiklikler uygulanıyor…');
    this._log('sudo apt install ile sürücü değişiklikleri uygulanıyor…', 'cmd');

    let steps = [];
    changes.forEach((ch) => {
      const dev = this._device(ch.deviceId);
      const to = this._driver(ch.to);
      const from = this._driver(ch.from);
      if (ch.from !== 'none' && ch.from !== ch.to) {
        steps.push([`${dev.vendorLabel}: ${from.name} kaldırılıyor…`, 'out']);
        steps.push([`apt remove --purge ${from.name} tamamlandı`, 'ok']);
      }
      if (ch.to !== 'none') {
        steps.push([`${dev.vendorLabel}: ${to.name} (${to.version}) indiriliyor… [${to.size}]`, 'out']);
        steps.push([`${to.name} kuruluyor ve DKMS modülleri derleniyor…`, 'out']);
        steps.push([`${to.name} etkinleştirildi`, 'ok']);
      } else {
        steps.push([`${dev.vendorLabel}: aygıt devre dışı bırakıldı`, 'out']);
      }
    });
    steps.push(['initramfs güncelleniyor (update-initramfs -u)…', 'out']);

    this._runSequence(steps, () => {
      changes.forEach((ch) => {
        const prev = this.state.applied[ch.deviceId];
        if (prev !== 'none' && prev !== ch.to) delete this.state.installed[prev];
        this.state.applied[ch.deviceId] = ch.to;
        if (ch.to !== 'none') {
          const to = this._driver(ch.to);
          this.state.installed[ch.to] = to.version;
        }
      });
      this._saveState();
      this.pendingRestart = true;
      this.busy = false;
      this._progressDone();
      this._log('Tüm değişiklikler uygulandı. Yeniden başlatma gerekli.', 'ok');
      this.elBanner.style.display = 'flex';
      this._renderDevices();
      this._updateApplyState();
      if (this.shell && this.shell.showToast) this.shell.showToast('Sürücüler Uygulandı', 'Değişiklikler için yeniden başlatma gerekli', '✅');
    });
  }

  _restartNow() {
    if (this.shell && this.shell.showToast) this.shell.showToast('Yeniden Başlatılıyor', 'Sistem yeniden başlatılıyor…', '🔄');
    this._log('sudo systemctl reboot', 'cmd');
    setTimeout(() => {
      this.pendingRestart = false;
      this.elBanner.style.display = 'none';
      if (this.shell && this.shell.showToast) this.shell.showToast('Sistem', 'Yeniden başlatma tamamlandı (simülasyon)', '🚀');
    }, 1200);
  }

  // ---- Progress & log helpers ---------------------------------------------
  _progressStart(label) {
    this.elProgressWrap.style.display = 'block';
    this.elProgressFill.style.width = '4%';
    this.elProgressLabel.textContent = label;
  }

  _progressTick(pct, label) {
    this.elProgressFill.style.width = pct + '%';
    if (label) this.elProgressLabel.textContent = label;
  }

  _progressDone() {
    this.elProgressFill.style.width = '100%';
    this.elProgressLabel.textContent = 'Tamamlandı';
    setTimeout(() => {
      if (this.elProgressWrap) this.elProgressWrap.style.display = 'none';
    }, 900);
  }

  _runSequence(steps, done) {
    let i = 0;
    const total = steps.length;
    const step = () => {
      if (i >= total) { if (done) done(); return; }
      const [text, cls] = steps[i];
      this._log(text, cls);
      i++;
      this._progressTick(Math.round((i / total) * 96));
      this._logTimer = setTimeout(step, 260);
    };
    step();
  }

  _log(text, cls = 'out') {
    const line = document.createElement('div');
    line.className = 'dm-log-line dm-log-' + cls;
    const prefix = cls === 'cmd' ? '$ ' : (cls === 'ok' ? '✔ ' : (cls === 'warn' ? '! ' : '  '));
    line.textContent = prefix + text;
    this.elLog.appendChild(line);
    this.elLog.scrollTop = this.elLog.scrollHeight;
  }
}

window.LinOSDriverManager = LinOSDriverManager;
