/**
 * LinOS Metin Düzenleyici (Text Editor) Application Module
 * - Sekme sistemi (çoklu belge)
 * - Pencere gibi davranan, sürüklenebilir ve kapatılabilir Ayarlar penceresi
 *   (yazı tipi, yazı boyutu, satır numaraları)
 */
class LinOSTextEditor {
  constructor(shell) {
    this.shell = shell;
    this.settings = this._loadSettings();
    this.docs = [{ id: this._uid(), title: 'Belge 1', content: '', fileName: null }];
    this.activeId = this.docs[0].id;
    this._drag = null;
  }

  _uid() {
    return 'doc-' + Math.random().toString(36).slice(2, 9);
  }

  _loadSettings() {
    const defaults = { fontFamily: 'Inter', fontSize: 14, lineNumbers: true };
    try {
      const saved = JSON.parse(localStorage.getItem('linos_texteditor_settings') || '{}');
      return Object.assign(defaults, saved);
    } catch (e) {
      return defaults;
    }
  }

  _saveSettings() {
    try {
      localStorage.setItem('linos_texteditor_settings', JSON.stringify(this.settings));
    } catch (e) {}
  }

  render(container) {
    container.innerHTML = `
      <div class="te-app">
        <div class="te-toolbar">
          <div class="te-toolbar-left">
            <button type="button" class="te-btn te-file-btn" id="te-file-btn">📄 Dosya ▾</button>
            <div class="te-menu" id="te-file-menu">
              <button type="button" class="te-menu-item" id="te-open">📂 Dosya Aç</button>
              <button type="button" class="te-menu-item" id="te-save">💾 Kaydet</button>
              <button type="button" class="te-menu-item" id="te-save-as">📝 Farklı Kaydet</button>
            </div>
          </div>
          <div class="te-toolbar-actions">
            <button type="button" class="te-btn" id="te-clear-btn" title="Temizle">🗑️</button>
            <button type="button" class="te-btn" id="te-settings-btn" title="Ayarlar">⚙️</button>
          </div>
        </div>

        <div class="te-tabs" id="te-tabs">
          <button type="button" class="te-tab-add" id="te-tab-add" title="Yeni Sekme">+</button>
        </div>

        <div class="te-body">
          <div class="te-gutter" id="te-gutter"></div>
          <textarea class="te-area" id="te-area" spellcheck="false" placeholder="Metninizi buraya yazın..."></textarea>
        </div>

        <div class="te-statusbar" id="te-statusbar">
          <span class="te-stat"><b id="te-stat-chars">0</b> Karakter</span>
          <span class="te-stat"><b id="te-stat-lines">1</b> Satır</span>
          <span class="te-stat">Karakter Seti: <b id="te-stat-charset">UTF-8</b></span>
        </div>

        <div class="te-settings-window" id="te-settings-window">
          <div class="te-settings-header" id="te-settings-header">
            <span class="te-settings-title">Ayarlar</span>
            <button type="button" class="te-settings-close" id="te-settings-close" title="Kapat">✕</button>
          </div>
          <div class="te-settings-content">
            <div class="te-settings-row">
              <label for="te-font-family">Yazı Tipi</label>
              <select id="te-font-family" class="te-select">
                <option value="Inter">Inter (Varsayılan)</option>
                <option value="'JetBrains Mono', monospace">JetBrains Mono (Kod)</option>
                <option value="monospace">Monospace (Sistem)</option>
                <option value="serif">Serif</option>
                <option value="sans-serif">Sans-serif</option>
              </select>
            </div>

            <div class="te-settings-row">
              <label for="te-font-size">Yazı Boyutu <span id="te-font-size-val">${this.settings.fontSize}px</span></label>
              <input type="range" id="te-font-size" class="te-range" min="10" max="32" step="1" value="${this.settings.fontSize}" />
            </div>

            <div class="te-settings-row te-settings-switch-row">
              <label for="te-line-numbers">Satır Numaraları</label>
              <label class="te-switch">
                <input type="checkbox" id="te-line-numbers" ${this.settings.lineNumbers ? 'checked' : ''} />
                <span class="te-switch-slider"></span>
              </label>
            </div>
          </div>
        </div>
      </div>
    `;

    this.elApp = container.querySelector('.te-app');
    this.elArea = container.querySelector('#te-area');
    this.elGutter = container.querySelector('#te-gutter');
    this.elStatChars = container.querySelector('#te-stat-chars');
    this.elStatLines = container.querySelector('#te-stat-lines');
    this.elStatCharset = container.querySelector('#te-stat-charset');
    this.elTabs = container.querySelector('#te-tabs');
    this.elTabAdd = container.querySelector('#te-tab-add');
    this.elFileBtn = container.querySelector('#te-file-btn');
    this.elFileMenu = container.querySelector('#te-file-menu');
    this.elSettingsBtn = container.querySelector('#te-settings-btn');
    this.elSettingsWindow = container.querySelector('#te-settings-window');
    this.elSettingsHeader = container.querySelector('#te-settings-header');
    this.elSettingsClose = container.querySelector('#te-settings-close');
    this.elFontFamily = container.querySelector('#te-font-family');
    this.elFontSize = container.querySelector('#te-font-size');
    this.elFontSizeVal = container.querySelector('#te-font-size-val');
    this.elLineNumbers = container.querySelector('#te-line-numbers');

    // Toolbar actions
    container.querySelector('#te-clear-btn').addEventListener('click', () => {
      const doc = this._activeDoc();
      doc.content = '';
      this.elArea.value = '';
      this._updateGutter();
      this.elArea.focus();
    });

    // File menu (dropdown)
    this.elFileBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      const open = this.elFileMenu.classList.toggle('open');
      if (open) this.elSettingsWindow.classList.remove('open');
    });
    container.querySelector('#te-open').addEventListener('click', () => {
      this._closeFileMenu();
      this._open();
    });
    container.querySelector('#te-save').addEventListener('click', () => {
      this._closeFileMenu();
      this._save(false);
    });
    container.querySelector('#te-save-as').addEventListener('click', () => {
      this._closeFileMenu();
      this._save(true);
    });
    container.addEventListener('click', (e) => {
      if (!this.elFileMenu.classList.contains('open')) return;
      if (!this.elFileMenu.contains(e.target) && e.target !== this.elFileBtn) {
        this._closeFileMenu();
      }
    });

    // Settings window: open/close + drag
    this.elSettingsBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      this.elSettingsWindow.classList.toggle('open');
    });
    this.elSettingsClose.addEventListener('click', () => {
      this.elSettingsWindow.classList.remove('open');
    });
    this._setupSettingsDrag();

    // Tab add
    this.elTabAdd.addEventListener('click', () => this._addTab());

    // Apply persisted settings to form controls
    this.elFontFamily.value = this.settings.fontFamily;
    this.elFontSize.value = this.settings.fontSize;
    this.elFontSizeVal.textContent = `${this.settings.fontSize}px`;

    // Settings controls
    this.elFontFamily.addEventListener('change', () => {
      this.settings.fontFamily = this.elFontFamily.value;
      this._applySettings();
      this._saveSettings();
    });
    this.elFontSize.addEventListener('input', () => {
      this.settings.fontSize = parseInt(this.elFontSize.value, 10);
      this.elFontSizeVal.textContent = `${this.settings.fontSize}px`;
      this._applySettings();
      this._saveSettings();
    });
    this.elLineNumbers.addEventListener('change', () => {
      this.settings.lineNumbers = this.elLineNumbers.checked;
      this._applySettings();
      this._updateGutter();
      this._saveSettings();
    });

    this.elArea.addEventListener('input', () => {
      this._activeDoc().content = this.elArea.value;
      this._updateGutter();
      this._updateStats();
    });
    this.elArea.addEventListener('scroll', () => {
      this.elGutter.scrollTop = this.elArea.scrollTop;
    });

    this._applySettings();
    this._renderTabs();
    this._loadActive();
    setTimeout(() => this.elArea.focus(), 50);
  }

  // ---- Tabs ----------------------------------------------------------------
  _activeDoc() {
    return this.docs.find((d) => d.id === this.activeId) || this.docs[0];
  }

  _renderTabs() {
    this.elTabs.querySelectorAll('.te-tab').forEach((t) => t.remove());
    this.docs.forEach((doc) => {
      const tab = document.createElement('button');
      tab.type = 'button';
      tab.className = 'te-tab' + (doc.id === this.activeId ? ' active' : '');
      tab.innerHTML = `<span class="te-tab-title"></span><span class="te-tab-close" title="Sekmeyi Kapat">✕</span>`;
      tab.querySelector('.te-tab-title').textContent = doc.title;
      tab.querySelector('.te-tab-title').addEventListener('click', () => this._switchTab(doc.id));
      tab.querySelector('.te-tab-close').addEventListener('click', (e) => {
        e.stopPropagation();
        this._closeTab(doc.id);
      });
      this.elTabs.insertBefore(tab, this.elTabAdd);
    });
  }

  _switchTab(id) {
    if (id === this.activeId) return;
    this._saveActive();
    this.activeId = id;
    this._loadActive();
    this._renderTabs();
  }

  _addTab() {
    this._saveActive();
    const doc = { id: this._uid(), title: 'Belge ' + (this.docs.length + 1), content: '', fileName: null };
    this.docs.push(doc);
    this.activeId = doc.id;
    this._loadActive();
    this._renderTabs();
    this.elArea.focus();
  }

  _closeTab(id) {
    if (this.docs.length <= 1) {
      const doc = this.docs[0];
      doc.content = '';
      if (id === this.activeId) {
        this.elArea.value = '';
        this._updateGutter();
      }
      return;
    }
    const idx = this.docs.findIndex((d) => d.id === id);
    this.docs.splice(idx, 1);
    if (id === this.activeId) {
      const newActive = this.docs[Math.max(0, idx - 1)];
      this.activeId = newActive.id;
      this._loadActive();
    }
    this._renderTabs();
  }

  _saveActive() {
    const doc = this._activeDoc();
    doc.content = this.elArea.value;
  }

  _loadActive() {
    const doc = this._activeDoc();
    this.elArea.value = doc ? doc.content : '';
    this._updateGutter();
    this._updateStats();
  }

  _updateStats() {
    const text = this.elArea.value;
    const chars = text.length;
    const lines = text.split('\n').length || 1;
    const charset = /[^\x00-\x7F]/.test(text) ? 'UTF-8' : 'ASCII';
    if (this.elStatChars) this.elStatChars.textContent = chars;
    if (this.elStatLines) this.elStatLines.textContent = lines;
    if (this.elStatCharset) this.elStatCharset.textContent = charset;
  }

  // ---- Settings window drag ------------------------------------------------
  _setupSettingsDrag() {
    const header = this.elSettingsHeader;
    header.addEventListener('mousedown', (e) => {
      if (e.target.closest('.te-settings-close')) return;
      const win = this.elSettingsWindow;
      const rect = win.getBoundingClientRect();
      this._drag = { dx: e.clientX - rect.left, dy: e.clientY - rect.top };
      win.style.right = 'auto';

      const onMove = (ev) => {
        if (!this._drag) return;
        const parent = this.elApp.getBoundingClientRect();
        let left = ev.clientX - parent.left - this._drag.dx;
        let top = ev.clientY - parent.top - this._drag.dy;
        left = Math.max(0, Math.min(left, parent.width - win.offsetWidth));
        top = Math.max(0, Math.min(top, parent.height - win.offsetHeight));
        win.style.left = left + 'px';
        win.style.top = top + 'px';
      };
      const onUp = () => {
        this._drag = null;
        document.removeEventListener('mousemove', onMove);
        document.removeEventListener('mouseup', onUp);
      };
      document.addEventListener('mousemove', onMove);
      document.addEventListener('mouseup', onUp);
    });
  }

  // ---- File menu / saving --------------------------------------------------
  _closeFileMenu() {
    this.elFileMenu.classList.remove('open');
  }

  async _open() {
    let text = null;
    let name = null;

    // Preferred: native file open picker (File System Access API)
    if (window.showOpenFilePicker) {
      try {
        const [handle] = await window.showOpenFilePicker({
          types: [{
            description: 'Metin Dosyası',
            accept: { 'text/plain': ['.txt', '.md', '.json', '.csv', '.log'] }
          }]
        });
        const file = await handle.getFile();
        text = await file.text();
        name = file.name;
      } catch (e) {
        if (e && e.name === 'AbortError') return; // user cancelled
      }
    }

    // Fallback: hidden <input type="file">
    if (text === null) {
      const result = await this._openViaInput();
      if (!result) return;
      text = result.text;
      name = result.name;
    }

    if (text === null) return;

    this._saveActive();
    const doc = { id: this._uid(), title: name, content: text, fileName: name };
    this.docs.push(doc);
    this.activeId = doc.id;
    this._loadActive();
    this._renderTabs();
    this.elArea.focus();
    if (this.shell && typeof this.shell.showToast === 'function') {
      this.shell.showToast('Metin Düzenleyici', `“${name}” açıldı`, '📂');
    }
  }

  _openViaInput() {
    return new Promise((resolve) => {
      const input = document.createElement('input');
      input.type = 'file';
      input.accept = '.txt,.md,.json,.csv,.log,text/*';
      input.style.display = 'none';
      document.body.appendChild(input);
      input.addEventListener('change', async () => {
        const f = input.files && input.files[0];
        input.remove();
        if (!f) return resolve(null);
        try {
          resolve({ text: await f.text(), name: f.name });
        } catch (e) {
          resolve(null);
        }
      });
      input.addEventListener('cancel', () => {
        input.remove();
        resolve(null);
      });
      input.click();
    });
  }

  _download(filename, text) {
    const blob = new Blob([text], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    setTimeout(() => {
      URL.revokeObjectURL(url);
      a.remove();
    }, 100);
  }

  async _save(asNew) {
    this._saveActive();
    const doc = this._activeDoc();
    const suggested = doc.fileName || 'belge.txt';
    let name = null;

    // Preferred: native file save picker (File System Access API, localhost/secure)
    if (window.showSaveFilePicker) {
      try {
        const handle = await window.showSaveFilePicker({
          suggestedName: suggested,
          types: [{ description: 'Metin Dosyası', accept: { 'text/plain': ['.txt'] } }]
        });
        const writable = await handle.createWritable();
        await writable.write(doc.content);
        await writable.close();
        name = handle.name;
      } catch (e) {
        if (e && e.name === 'AbortError') return; // user cancelled
      }
    }

    // Fallback: download, or prompt for a name on "Save As"
    if (!name) {
      let fname = suggested;
      if (asNew || !doc.fileName) {
        const input = window.prompt('Dosya adı:', suggested);
        if (input === null) return; // cancelled
        fname = input.trim() || suggested;
      }
      this._download(fname, doc.content);
      name = fname;
    }

    if (name) {
      doc.fileName = name;
      doc.title = name;
      this._renderTabs();
      if (this.shell && typeof this.shell.showToast === 'function') {
        this.shell.showToast('Metin Düzenleyici', `“${name}” kaydedildi`, '📝');
      }
    }
  }

  // ---- Appearance ----------------------------------------------------------
  _applySettings() {
    const ff = this.settings.fontFamily;
    const fs = this.settings.fontSize + 'px';
    this.elArea.style.fontFamily = ff;
    this.elArea.style.fontSize = fs;
    this.elGutter.style.fontFamily = ff;
    this.elGutter.style.fontSize = fs;
    this.elGutter.style.display = this.settings.lineNumbers ? 'block' : 'none';
  }

  _updateGutter() {
    if (!this.settings.lineNumbers) return;
    const lines = this.elArea.value.split('\n').length || 1;
    const frag = document.createDocumentFragment();
    for (let i = 1; i <= lines; i++) {
      const d = document.createElement('div');
      d.className = 'te-gutter-line';
      d.textContent = i;
      frag.appendChild(d);
    }
    this.elGutter.replaceChildren(frag);
    this.elGutter.scrollTop = this.elArea.scrollTop;
  }
}

window.LinOSTextEditor = LinOSTextEditor;
