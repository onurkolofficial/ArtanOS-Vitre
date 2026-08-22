/**
 * LinOS Files (File Manager) Application Module
 */
class LinOSFiles {
  constructor(shell) {
    this.shell = shell;
  }

  render(container) {
    container.innerHTML = `
      <div class="files-layout">
        <div class="files-sidebar">
          <div class="files-sidebar-title">Favoriler</div>
          <div class="files-sidebar-item active">🏠 Ana Dizin</div>
          <div class="files-sidebar-item">📁 Masaüstü</div>
          <div class="files-sidebar-item">📄 Belgeler</div>
          <div class="files-sidebar-item">📥 İndirilenler</div>
          <div class="files-sidebar-item">🎵 Müzik</div>
          <div class="files-sidebar-item">🖼️ Resimler</div>
          <div class="files-sidebar-item">🎬 Videolar</div>
        </div>
        <div class="files-content">
          <div class="files-item-card">
            <div class="files-item-icon">📁</div>
            <div class="files-item-name">wallpapers</div>
          </div>
          <div class="files-item-card">
            <div class="files-item-icon">📁</div>
            <div class="files-item-name">Projeler</div>
          </div>
          <div class="files-item-card">
            <div class="files-item-icon">📁</div>
            <div class="files-item-name">Belgeler</div>
          </div>
          <div class="files-item-card">
            <div class="files-item-icon">📄</div>
            <div class="files-item-name">notlar.txt</div>
          </div>
          <div class="files-item-card">
            <div class="files-item-icon">📝</div>
            <div class="files-item-name">README.md</div>
          </div>
        </div>
      </div>
    `;
  }
}

window.LinOSFiles = LinOSFiles;
