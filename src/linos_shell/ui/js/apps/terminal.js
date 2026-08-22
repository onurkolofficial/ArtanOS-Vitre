/**
 * LinOS Terminal Application Module
 * Features: In-app customization (font sizes, theme presets, custom colors, fonts),
 * clipboard copy/paste, drag selection, and command execution.
 */
class LinOSTerminal {
  constructor(shell) {
    this.shell = shell;

    // Available theme presets
    this.themePresets = {
      'linos-dark': {
        name: 'LinOS Dark',
        icon: '🖤',
        bg: '#0e121a',
        fg: '#38bdf8',
        prompt: '#10b981'
      },
      'matrix': {
        name: 'Matrix Green',
        icon: '⚡',
        bg: '#071207',
        fg: '#22c55e',
        prompt: '#4ade80'
      },
      'cyberpunk': {
        name: 'Cyberpunk Neon',
        icon: '🌌',
        bg: '#0f0b1e',
        fg: '#e879f9',
        prompt: '#38bdf8'
      },
      'ocean': {
        name: 'Ocean Dracula',
        icon: '🌊',
        bg: '#0d1117',
        fg: '#58a6ff',
        prompt: '#f0883e'
      },
      'amber': {
        name: 'Retro Amber',
        icon: '☕',
        bg: '#120f06',
        fg: '#fbbf24',
        prompt: '#f59e0b'
      },
      'pure-light': {
        name: 'Pure Light',
        icon: '☀️',
        bg: '#f4f4f5',
        fg: '#18181b',
        prompt: '#2563eb'
      }
    };

    // Load or initialize terminal settings
    this.config = this.loadConfig();
  }

  loadConfig() {
    const defaultConfig = {
      theme: 'linos-dark',
      fontSize: 13,
      fontFamily: "'JetBrains Mono', 'Fira Code', monospace",
      bg: '#0e121a',
      fg: '#38bdf8',
      prompt: '#10b981',
      opacity: 0.96
    };

    try {
      const saved = JSON.parse(localStorage.getItem('linos_terminal_config'));
      if (saved && typeof saved === 'object') {
        return { ...defaultConfig, ...saved };
      }
    } catch (e) {
      console.warn('Terminal config load error:', e);
    }
    return defaultConfig;
  }

  saveConfig() {
    try {
      localStorage.setItem('linos_terminal_config', JSON.stringify(this.config));
    } catch (e) {
      console.error('Failed to save terminal config:', e);
    }
  }

  applyConfigToWrapper(wrapper) {
    if (!wrapper) return;
    wrapper.style.setProperty('--term-bg', this.config.bg);
    wrapper.style.setProperty('--term-fg', this.config.fg);
    wrapper.style.setProperty('--term-prompt', this.config.prompt);
    wrapper.style.setProperty('--term-font-size', `${this.config.fontSize}px`);
    wrapper.style.setProperty('--term-font', this.config.fontFamily);
  }

  toggleSettings(winId) {
    const body = document.getElementById(`body-${winId}`);
    if (!body) return;
    const drawer = body.querySelector('.terminal-settings-drawer');
    const winEl = document.getElementById(winId);
    const settingsBtn = winEl?.querySelector('.win-terminal-settings');

    if (drawer) {
      const isOpen = drawer.classList.toggle('open');
      if (settingsBtn) {
        settingsBtn.classList.toggle('active', isOpen);
      }
    }
  }

  render(container) {
    container.innerHTML = `
      <div class="terminal-wrapper" id="term-wrap-${Date.now()}">
        <!-- Terminal Console Main View -->
        <div class="terminal-view" tabindex="0">
          <div class="term-line" style="color:var(--term-prompt, #10b981);font-weight:bold;">
            LinOS Linux 1.0 (Debian Tabanlı) - Kernel 6.18.33-linos
          </div>
          <div class="term-line" style="color:var(--term-fg, #38bdf8);opacity:0.85;">
            Kullanılabilir komutlar için 'help', 'neofetch' veya 'store' yazabilirsiniz.
          </div>
          <div id="term-history" style="display:flex;flex-direction:column;gap:4px;"></div>
          <div class="term-input-row">
            <span class="term-prompt">user@linos:~$</span>
            <input type="text" class="term-input" id="term-cmd-input" autofocus spellcheck="false" autocomplete="off" />
          </div>
        </div>

        <!-- Terminal In-App Settings Drawer -->
        <div class="terminal-settings-drawer">
          <div class="term-settings-header">
            <div class="term-settings-title">⚙️ Terminal Ayarları</div>
            <button class="term-settings-close-btn" title="Kapat">✕</button>
          </div>
          
          <div class="term-settings-body">
            <!-- Section 1: Presets -->
            <div>
              <div class="term-settings-section-title">🎨 Renk Teması</div>
              <div class="term-theme-presets-grid" id="term-presets-grid"></div>
            </div>

            <!-- Section 2: Font Size -->
            <div>
              <div class="term-settings-section-title">🔤 Yazı Boyutu</div>
              <div class="term-font-size-control">
                <button class="term-font-size-btn" id="term-font-minus">−</button>
                <span class="term-font-size-val" id="term-font-size-txt">${this.config.fontSize}px</span>
                <button class="term-font-size-btn" id="term-font-plus">+</button>
              </div>
              <div class="term-pills-row">
                <button class="term-pill-btn ${this.config.fontSize === 11 ? 'active' : ''}" data-size="11">Küçük (11px)</button>
                <button class="term-pill-btn ${this.config.fontSize === 13 ? 'active' : ''}" data-size="13">Normal (13px)</button>
                <button class="term-pill-btn ${this.config.fontSize === 16 ? 'active' : ''}" data-size="16">Büyük (16px)</button>
                <button class="term-pill-btn ${this.config.fontSize === 18 ? 'active' : ''}" data-size="18">X-Large (18px)</button>
              </div>
            </div>

            <!-- Section 3: Custom Colors -->
            <div>
              <div class="term-settings-section-title">🎯 Özel Renkler</div>
              <div style="display:flex;flex-direction:column;gap:6px;">
                <div class="term-color-row">
                  <span class="term-color-label">Arka Plan Rengi</span>
                  <div class="term-color-input-wrap">
                    <input type="color" class="term-color-input" id="term-color-bg" value="${this.config.bg.startsWith('#') ? this.config.bg : '#0e121a'}" />
                  </div>
                </div>
                <div class="term-color-row">
                  <span class="term-color-label">Metin Rengi</span>
                  <div class="term-color-input-wrap">
                    <input type="color" class="term-color-input" id="term-color-fg" value="${this.config.fg.startsWith('#') ? this.config.fg : '#38bdf8'}" />
                  </div>
                </div>
                <div class="term-color-row">
                  <span class="term-color-label">Komut İstemi (Prompt)</span>
                  <div class="term-color-input-wrap">
                    <input type="color" class="term-color-input" id="term-color-prompt" value="${this.config.prompt.startsWith('#') ? this.config.prompt : '#10b981'}" />
                  </div>
                </div>
              </div>
            </div>

            <!-- Section 4: Font Family -->
            <div>
              <div class="term-settings-section-title">🖋️ Yazı Tipi Ailesi</div>
              <select class="term-select" id="term-font-family-select">
                <option value="'JetBrains Mono', monospace" ${this.config.fontFamily.includes('JetBrains') ? 'selected' : ''}>JetBrains Mono</option>
                <option value="'Fira Code', monospace" ${this.config.fontFamily.includes('Fira') ? 'selected' : ''}>Fira Code</option>
                <option value="'Cascadia Code', monospace" ${this.config.fontFamily.includes('Cascadia') ? 'selected' : ''}>Cascadia Code</option>
                <option value="'Courier New', monospace" ${this.config.fontFamily.includes('Courier') ? 'selected' : ''}>Courier New</option>
                <option value="monospace" ${this.config.fontFamily === 'monospace' ? 'selected' : ''}>Sistem Monospace</option>
              </select>
            </div>
          </div>

          <div class="term-settings-footer">
            <button class="term-btn-reset" id="term-btn-reset">Varsayılana Dön</button>
            <button class="term-btn-apply" id="term-btn-done">Tamam</button>
          </div>
        </div>
      </div>
    `;

    const wrapper = container.querySelector('.terminal-wrapper');
    const termView = container.querySelector('.terminal-view');
    const input = container.querySelector('#term-cmd-input');
    const history = container.querySelector('#term-history');
    const drawer = container.querySelector('.terminal-settings-drawer');
    const closeDrawerBtn = container.querySelector('.term-settings-close-btn');
    const doneBtn = container.querySelector('#term-btn-done');
    const resetBtn = container.querySelector('#term-btn-reset');
    const presetsGrid = container.querySelector('#term-presets-grid');

    // Apply current settings
    this.applyConfigToWrapper(wrapper);

    // Render Preset Theme Cards
    Object.entries(this.themePresets).forEach(([key, preset]) => {
      const card = document.createElement('div');
      card.className = `term-theme-card ${this.config.theme === key ? 'active' : ''}`;
      card.dataset.themeKey = key;
      card.innerHTML = `
        <div class="term-theme-card-name">
          <span>${preset.icon} ${preset.name}</span>
          ${this.config.theme === key ? '<span style="color:var(--accent-primary);font-size:11px;">✓</span>' : ''}
        </div>
        <div class="term-theme-card-preview">
          <div class="term-theme-dot" style="background:${preset.bg};" title="Arka Plan"></div>
          <div class="term-theme-dot" style="background:${preset.fg};" title="Metin"></div>
          <div class="term-theme-dot" style="background:${preset.prompt};" title="Prompt"></div>
        </div>
      `;

      card.addEventListener('click', () => {
        this.config.theme = key;
        this.config.bg = preset.bg;
        this.config.fg = preset.fg;
        this.config.prompt = preset.prompt;
        this.saveConfig();
        this.applyConfigToWrapper(wrapper);

        // Update inputs
        container.querySelector('#term-color-bg').value = preset.bg;
        container.querySelector('#term-color-fg').value = preset.fg;
        container.querySelector('#term-color-prompt').value = preset.prompt;

        // Update active class
        presetsGrid.querySelectorAll('.term-theme-card').forEach(c => {
          c.classList.toggle('active', c.dataset.themeKey === key);
          const check = c.querySelector('span:nth-child(2)');
          if (check) check.remove();
          if (c.dataset.themeKey === key) {
            c.querySelector('.term-theme-card-name').insertAdjacentHTML('beforeend', '<span style="color:var(--accent-primary);font-size:11px;">✓</span>');
          }
        });
      });

      presetsGrid.appendChild(card);
    });

    // Font Size Stepper
    const fontSizeTxt = container.querySelector('#term-font-size-txt');
    const updateFontSize = (newSize) => {
      this.config.fontSize = Math.min(24, Math.max(10, newSize));
      fontSizeTxt.textContent = `${this.config.fontSize}px`;
      this.saveConfig();
      this.applyConfigToWrapper(wrapper);

      container.querySelectorAll('.term-pill-btn').forEach(btn => {
        btn.classList.toggle('active', parseInt(btn.dataset.size) === this.config.fontSize);
      });
    };

    container.querySelector('#term-font-minus')?.addEventListener('click', () => {
      updateFontSize(this.config.fontSize - 1);
    });

    container.querySelector('#term-font-plus')?.addEventListener('click', () => {
      updateFontSize(this.config.fontSize + 1);
    });

    container.querySelectorAll('.term-pill-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        updateFontSize(parseInt(btn.dataset.size));
      });
    });

    // Custom Color Inputs
    const colorBg = container.querySelector('#term-color-bg');
    const colorFg = container.querySelector('#term-color-fg');
    const colorPrompt = container.querySelector('#term-color-prompt');

    colorBg?.addEventListener('input', (e) => {
      this.config.bg = e.target.value;
      this.config.theme = 'custom';
      this.saveConfig();
      this.applyConfigToWrapper(wrapper);
    });

    colorFg?.addEventListener('input', (e) => {
      this.config.fg = e.target.value;
      this.config.theme = 'custom';
      this.saveConfig();
      this.applyConfigToWrapper(wrapper);
    });

    colorPrompt?.addEventListener('input', (e) => {
      this.config.prompt = e.target.value;
      this.config.theme = 'custom';
      this.saveConfig();
      this.applyConfigToWrapper(wrapper);
    });

    // Font Family Select
    container.querySelector('#term-font-family-select')?.addEventListener('change', (e) => {
      this.config.fontFamily = e.target.value;
      this.saveConfig();
      this.applyConfigToWrapper(wrapper);
    });

    // Close / Done Drawer
    const closeDrawer = () => {
      drawer.classList.remove('open');
      const winEl = container.closest('.linos-window');
      const settingsBtn = winEl?.querySelector('.win-terminal-settings');
      if (settingsBtn) settingsBtn.classList.remove('active');
      input?.focus();
    };

    closeDrawerBtn?.addEventListener('click', closeDrawer);
    doneBtn?.addEventListener('click', closeDrawer);

    // Reset to defaults
    resetBtn?.addEventListener('click', () => {
      localStorage.removeItem('linos_terminal_config');
      this.config = this.loadConfig();
      this.applyConfigToWrapper(wrapper);
      this.render(container);
    });

    // Click to focus input (respects user mouse text selection)
    let isMouseDown = false;
    let mouseDragged = false;

    termView.addEventListener('mousedown', () => {
      isMouseDown = true;
      mouseDragged = false;
    });

    termView.addEventListener('mousemove', (e) => {
      if (isMouseDown && e.buttons === 1) {
        mouseDragged = true;
      }
    });

    termView.addEventListener('mouseup', () => {
      isMouseDown = false;
      const selection = window.getSelection()?.toString();
      if (!mouseDragged && (!selection || selection.length === 0)) {
        if (!drawer.classList.contains('open')) {
          input.focus();
        }
      }
    });

    termView.addEventListener('click', () => {
      const selection = window.getSelection()?.toString();
      if (!mouseDragged && (!selection || selection.length === 0)) {
        if (!drawer.classList.contains('open')) {
          input.focus();
        }
      }
    });

    // Keyboard shortcuts handler: CTRL+C and CTRL+V
    const handleTerminalKeys = async (e) => {
      const isCtrl = e.ctrlKey || e.metaKey;
      if (isCtrl && (e.key === 'c' || e.key === 'C')) {
        const selectedText = window.getSelection()?.toString();
        if (selectedText && selectedText.length > 0) {
          try {
            await navigator.clipboard.writeText(selectedText);
          } catch (err) {
            document.execCommand('copy');
          }
        } else {
          e.preventDefault();
          const cmd = input.value;
          const cancelLine = document.createElement('div');
          cancelLine.className = 'term-line';
          cancelLine.innerHTML = `<span class="term-prompt">user@linos:~$</span> ${cmd}^C`;
          history.appendChild(cancelLine);
          input.value = '';
          termView.scrollTop = termView.scrollHeight;
        }
      } else if (isCtrl && (e.key === 'v' || e.key === 'V')) {
        if (document.activeElement !== input) {
          input.focus();
        }
      }
    };

    termView.addEventListener('keydown', handleTerminalKeys);

    input.addEventListener('keydown', (e) => {
      if (e.ctrlKey || e.metaKey) {
        handleTerminalKeys(e);
        if (e.defaultPrevented) return;
      }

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
            • <b>settings</b> : Terminal ayarlar çekmecesini açar<br>
            • <b>neofetch</b> : Sistem bilgileri ve LinOS logo banneri<br>
            • <b>uname -a</b> : Linux Kernel bilgisi<br>
            • <b>apt update</b> : Paket listesini yeniler<br>
            • <b>ls</b> : Dizin içeriği<br>
            • <b>cat /etc/os-release</b> : Dağıtım ayrıntıları<br>
            • <b>clear</b> : Ekranı temizler
          `;
        } else if (cmd === 'settings') {
          drawer.classList.add('open');
          resLine.textContent = "Terminal ayarları açıldı.";
        } else if (cmd === 'store') {
          this.shell.openApp('store');
          resLine.textContent = "LinOS Mağaza açılıyor...";
        } else if (cmd === 'apt update') {
          resLine.innerHTML = "Hit:1 http://deb.debian.org/debian bookworm InRelease<br>Get:2 http://security.debian.org/debian-security bookworm-security InRelease<br>Fetched 280 kB in 1s. All packages are up to date.";
        } else if (cmd === 'neofetch') {
          resLine.innerHTML = `
<pre style="color:var(--term-fg, #38bdf8);line-height:1.25;font-family:inherit;margin:4px 0;">
   <span style="color:var(--term-prompt, #10b981);font-weight:bold;">██╗      ██╗</span>     <b>user</b>@<b>linos</b>
   <span style="color:var(--term-prompt, #10b981);font-weight:bold;">██║      ╚═╝</span>     ----------
   <span style="color:var(--term-prompt, #10b981);font-weight:bold;">██║      ██╗</span>     <b>OS:</b> LinOS Linux 1.0 (Debian Based)
   <span style="color:var(--term-prompt, #10b981);font-weight:bold;">██║      ██║</span>     <b>Host:</b> Custom Modular Desktop
   <span style="color:var(--term-prompt, #10b981);font-weight:bold;">███████╗ ██║</span>     <b>Kernel:</b> 6.18.33-linos
   <span style="color:var(--term-prompt, #10b981);font-weight:bold;">╚══════╝ ╚═╝</span>     <b>DE:</b> LinOS Custom Shell
                    <b>Developer:</b> Onur Kol (Türkiye 🇹🇷)
                    <b>Terminal Theme:</b> ${this.config.theme} (${this.config.fontSize}px)
                    <b>Store Apps:</b> ${this.shell.installedStoreApps.size} Installed
                    <b>Wallpaper:</b> ${this.shell.currentWallpaper}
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
        termView.scrollTop = termView.scrollHeight;
      }
    });

    setTimeout(() => input?.focus(), 50);
  }
}
