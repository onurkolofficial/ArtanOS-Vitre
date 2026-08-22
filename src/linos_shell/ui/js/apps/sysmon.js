/**
 * LinOS System Monitor Application Module
 */
class LinOSSysMon {
  constructor(shell) {
    this.shell = shell;
  }

  render(container) {
    container.innerHTML = `
      <div class="sysmon-layout">
        <div class="sysmon-cards-grid">
          <div class="sysmon-metric-card">
            <div class="sysmon-metric-header">
              <span>İŞLEMCİ KULLANIMI</span>
              <span>⚡</span>
            </div>
            <div class="sysmon-metric-value" style="color:var(--color-success);">%12</div>
            <div class="sysmon-progress-bar">
              <div class="sysmon-progress-fill" style="width:12%;background:var(--color-success);"></div>
            </div>
          </div>
          <div class="sysmon-metric-card">
            <div class="sysmon-metric-header">
              <span>RAM BELLEK</span>
              <span>🧠</span>
            </div>
            <div class="sysmon-metric-value" style="color:var(--accent-primary);">1.8 / 16 GB</div>
            <div class="sysmon-progress-bar">
              <div class="sysmon-progress-fill" style="width:11.2%;background:var(--accent-primary);"></div>
            </div>
          </div>
          <div class="sysmon-metric-card">
            <div class="sysmon-metric-header">
              <span>NVMe DEPOLAMA</span>
              <span>💾</span>
            </div>
            <div class="sysmon-metric-value" style="color:var(--color-warning);">45 / 512 GB</div>
            <div class="sysmon-progress-bar">
              <div class="sysmon-progress-fill" style="width:8.8%;background:var(--color-warning);"></div>
            </div>
          </div>
        </div>

        <div class="sysmon-table-container">
          <div style="padding:12px 14px;font-size:13px;font-weight:700;color:var(--text-main);border-bottom:1px solid var(--surface-border);">
            Aktif Süreçler & Kaynak Tüketimi
          </div>
          <table class="sysmon-table">
            <thead>
              <tr>
                <th>PID</th>
                <th>Uygulama</th>
                <th>Kullanıcı</th>
                <th>CPU</th>
                <th>RAM</th>
                <th>Durum</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>1024</td>
                <td><b style="color:var(--accent-primary);">linos-shell</b></td>
                <td>user</td>
                <td>1.1%</td>
                <td>78 MB</td>
                <td><span style="color:var(--color-success);">Çalışıyor</span></td>
              </tr>
              <tr>
                <td>950</td>
                <td>wayland-compositor</td>
                <td>user</td>
                <td>0.6%</td>
                <td>40 MB</td>
                <td><span style="color:var(--color-success);">Çalışıyor</span></td>
              </tr>
              <tr>
                <td>820</td>
                <td>pipewire-pulse</td>
                <td>user</td>
                <td>0.2%</td>
                <td>18 MB</td>
                <td><span style="color:var(--color-success);">Çalışıyor</span></td>
              </tr>
              <tr>
                <td>612</td>
                <td>systemd</td>
                <td>root</td>
                <td>0.0%</td>
                <td>12 MB</td>
                <td><span style="color:var(--color-success);">Çalışıyor</span></td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    `;
  }
}

window.LinOSSysMon = LinOSSysMon;
