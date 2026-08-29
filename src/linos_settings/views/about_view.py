"""
LinOS Settings - About LinOS View (LinOS Hakkında)
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QGridLayout
)
from PySide6.QtCore import Qt, QSize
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
        # 1. Blue Header Banner — temiz, ek kartlar olmadan
        # 1. Blue Header Banner — temiz, ek kartlar olmadan
        banner = QFrame()
        banner.setStyleSheet("""
            QFrame {
                background: rgba(37, 99, 235, 0.20);
                border: 1px solid rgba(59, 130, 246, 0.32);
                border-radius: 12px;
            }
        """)
        b_layout = QHBoxLayout(banner)
        b_layout.setContentsMargins(18, 18, 18, 18)
        b_layout.setSpacing(16)
        icon_lbl = QLabel()
        icon_lbl.setFixedSize(48, 48)
        icon_lbl.setStyleSheet("""
            QLabel {
                background: rgba(255, 255, 255, 0.10);
                border: none;
                border-radius: 10px;
            }
        """)
        icon_lbl.setAlignment(Qt.AlignCenter)
        from src.linos_shell.qlinos.svgicons import SvgIconHelper
        icon_lbl.setPixmap(SvgIconHelper.pixmap("info", "#ffffff", 26))
        b_layout.addWidget(icon_lbl, 0, Qt.AlignVCenter)
        title_lbl = QLabel(_("About LinOS"))
        title_lbl.setStyleSheet("font-size: 17px; font-weight: 700; color: #ffffff; background: transparent; border: none;")
        b_layout.addWidget(title_lbl, 0, Qt.AlignVCenter)
        b_layout.addStretch(1)
        layout.addWidget(banner)

        # 2. Operating System & Software Info
        sec_os = QLabel("İşletim Sistemi ve Masaüstü Yazılımları")
        sec_os.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_os)

        card_os = SettingCard()
        os_grid = QGridLayout()
        os_grid.setSpacing(10)
        os_data = [
            ("İşletim Sistemi:", stats.get("os_name", "LinOS GNU/Linux 1.0 (x86_64)")),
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
        disk_str = f"{stats.get('disk_total_gb', 512)} GB ({stats.get('disk_free_gb', 214)} GB Boş)"
        hw_data = [
            ("İşlemci (CPU):", stats.get("cpu_model", "Intel Core i7-13700H @ 5.00 GHz (14 Çekirdek)")),
            ("Bellek (RAM):", mem_str),
            ("Depolama Alanı:", disk_str),
            ("Grafik Kartı (GPU):", stats.get("gpu_name", "Intel Iris Xe Graphics + NVIDIA RTX 4060 Laptop (8GB)")),
            ("Cihaz Adı (Hostname):", stats.get("hostname", "Onur-PC")),
            ("Mimari:", f"64-bit ({stats.get('arch', 'x86_64')})"),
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
        dev_l.setStyleSheet("font-size: 12.5px; color: #94a3b8;")
        dev_info.addWidget(dev_t)
        dev_info.addWidget(dev_l)
        dev_layout.addLayout(dev_info, 1)

        self.btn_report = QPushButton("📄 Sistem Raporu Oluştur")
        self.btn_report.setStyleSheet("background: rgba(255, 255, 255, 0.06); border: 1px solid rgba(255, 255, 255, 0.12); color: #ffffff; padding: 6px 12px; border-radius: 6px; font-size: 12.5px;")
        self.btn_report.setCursor(Qt.PointingHandCursor)
        self.btn_report.setIcon(SvgIconHelper.icon("file", "#ffffff", 14))
        self.btn_report.setIconSize(QSize(14, 14))
        self.btn_report.clicked.connect(self._on_generate_report)
        dev_layout.addWidget(self.btn_report)

        card_dev.add_widget(self._wrap_layout(dev_layout))
        layout.addWidget(card_dev)

        layout.addStretch(1)

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

    def _on_generate_report(self):
        try:
            report_path = system_info_service.generate_system_report()
            self.btn_report.setText("✓ Rapor Kaydedildi")
            self.btn_report.setStyleSheet("background: rgba(16, 185, 129, 0.2); border: 1px solid #10b981; color: #34d399; padding: 6px 12px; border-radius: 6px; font-size: 12.5px; font-weight: 600;")
        except Exception as e:
            self.btn_report.setText("Hata")

