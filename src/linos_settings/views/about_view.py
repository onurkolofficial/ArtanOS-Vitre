"""
LinOS Settings - About LinOS View (LinOS Hakkında)
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QGridLayout
)
from PySide6.QtCore import Qt
from src.linos_settings.widgets.cards import SettingCard, StatusBadge
from src.linos_shell.services.system_info import system_info_service
from src.linos_shell.i18n import _


class AboutView(QWidget):
    """
    About LinOS view: OS version, kernel, hardware specifications, developer credentials, and update checker.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        stats = system_info_service.get_stats()

        # 1. LinOS Banner Card
        banner = QFrame()
        banner.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(37, 99, 235, 0.28), stop:1 rgba(99, 102, 241, 0.22));
                border: 1px solid rgba(59, 130, 246, 0.35);
                border-radius: 8px;
                padding: 16px 20px;
            }
        """)
        b_layout = QHBoxLayout(banner)
        b_layout.setContentsMargins(14, 14, 14, 14)
        b_layout.setSpacing(14)

        logo_lbl = QLabel("💎")
        logo_lbl.setStyleSheet("font-size: 38px;")
        b_layout.addWidget(logo_lbl)

        b_info = QVBoxLayout()
        b_info.setSpacing(2)
        title_row = QHBoxLayout()
        title_lbl = QLabel("LinOS Linux 1.0")
        title_lbl.setStyleSheet("font-size: 18px; font-weight: 800; color: #ffffff;")
        badge = StatusBadge("Karakurt", "info")
        title_row.addWidget(title_lbl)
        title_row.addWidget(badge)
        title_row.addStretch(1)
        b_info.addLayout(title_row)

        desc_lbl = QLabel("Debian 12 Bookworm tabanlı modern, bağımsız ve hafif native masaüstü işletim sistemi")
        desc_lbl.setStyleSheet("font-size: 12px; color: #cbd5e1;")
        b_info.addWidget(desc_lbl)
        b_layout.addLayout(b_info, 1)

        btn_update = QPushButton("🔄 Güncellemeleri Denetle")
        btn_update.setStyleSheet("background: #3b82f6; border: 1px solid #2563eb; color: #ffffff; padding: 6px 14px; border-radius: 6px; font-size: 11.5px; font-weight: 600;")
        btn_update.setCursor(Qt.PointingHandCursor)
        b_layout.addWidget(btn_update)

        layout.addWidget(banner)

        # 2. Operating System & Software Info
        sec_os = QLabel("İşletim Sistemi ve Masaüstü Yazılımları")
        sec_os.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_os)

        card_os = SettingCard()
        os_grid = QGridLayout()
        os_grid.setSpacing(10)
        os_data = [
            ("İşletim Sistemi:", "LinOS GNU/Linux 1.0 (x86_64)"),
            ("Taban Dağıtım:", "Debian GNU/Linux 12 (Bookworm)"),
            ("Pencere Yöneticisi:", "Labwc (Wayland Compositor)"),
            ("Masaüstü Kabuğu:", "LinOS Shell (Native Qt6 / PySide6)"),
            ("Linux Çekirdeği:", stats.get("kernel", "6.18.33-linos-amd64")),
            ("Çalışma Süresi (Uptime):", stats.get("uptime", "4s 12dk")),
        ]
        for idx, (label, val) in enumerate(os_data):
            row = idx // 2
            col = (idx % 2) * 2
            lbl = QLabel(f"<b>{label}</b>")
            lbl.setStyleSheet("font-size: 12px; color: #a1a1aa;")
            v = QLabel(val)
            v.setStyleSheet("font-size: 12px; color: #ffffff;")
            os_grid.addWidget(lbl, row, col)
            os_grid.addWidget(v, row, col + 1)
        card_os.add_widget(self._wrap_layout(os_grid))
        layout.addWidget(card_os)

        # 3. Hardware Specifications
        sec_hw = QLabel("Donanım ve Sistem Özellikleri")
        sec_hw.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_hw)

        card_hw = SettingCard()
        hw_grid = QGridLayout()
        hw_grid.setSpacing(10)
        mem_str = f"{stats.get('mem_used_mb', 2100)} MB / {stats.get('mem_total_mb', 16384)} MB (%{stats.get('mem_percent', 18)})"
        hw_data = [
            ("İşlemci (CPU):", "Intel Core i7-13700H @ 5.00 GHz (14 Çekirdek, 20 İzlek)"),
            ("Bellek (RAM):", mem_str),
            ("Depolama Alanı:", "512 GB NVMe M.2 SSD (214 GB Boş)"),
            ("Grafik Kartı (GPU):", "Intel Iris Xe Graphics + NVIDIA RTX 4060 Laptop (8GB)"),
            ("Cihaz Adı (Hostname):", stats.get("hostname", "Onur-PC")),
            ("Mimari:", "64-bit (x86_64)"),
        ]
        for idx, (label, val) in enumerate(hw_data):
            row = idx // 2
            col = (idx % 2) * 2
            lbl = QLabel(f"<b>{label}</b>")
            lbl.setStyleSheet("font-size: 12px; color: #a1a1aa;")
            v = QLabel(val)
            v.setStyleSheet("font-size: 12px; color: #ffffff;")
            hw_grid.addWidget(lbl, row, col)
            hw_grid.addWidget(v, row, col + 1)
        card_hw.add_widget(self._wrap_layout(hw_grid))
        layout.addWidget(card_hw)

        # 4. Developer and Legal Credits
        sec_dev = QLabel("Geliştirici ve Telif Hakları")
        sec_dev.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_dev)

        card_dev = SettingCard()
        dev_layout = QHBoxLayout()
        dev_layout.setContentsMargins(4, 4, 4, 4)

        dev_info = QVBoxLayout()
        dev_info.setSpacing(2)
        dev_t = QLabel("Geliştirici: <b>Onur Kol</b> (LinOS Türkiye Projesi)")
        dev_t.setStyleSheet("font-size: 12.5px; color: #ffffff;")
        dev_l = QLabel("LinOS açık kaynak kodlu ve GNU Genel Kamu Lisansı v3.0 (GPL-3.0) ile dağıtılmaktadır.")
        dev_l.setStyleSheet("font-size: 11.5px; color: #94a3b8;")
        dev_info.addWidget(dev_t)
        dev_info.addWidget(dev_l)
        dev_layout.addLayout(dev_info, 1)

        btn_report = QPushButton("📄 Sistem Raporu Oluştur")
        btn_report.setStyleSheet("background: rgba(255, 255, 255, 0.06); border: 1px solid rgba(255, 255, 255, 0.12); color: #ffffff; padding: 6px 12px; border-radius: 6px; font-size: 11.5px;")
        btn_report.setCursor(Qt.PointingHandCursor)
        dev_layout.addWidget(btn_report)

        card_dev.add_widget(self._wrap_layout(dev_layout))
        layout.addWidget(card_dev)

        layout.addStretch(1)

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w
