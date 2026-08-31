"""
Vitre Settings - About Artan Linux View (Artan Linux Hakkında)
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QGridLayout
)
from PySide6.QtCore import Qt, QSize
from src.vitre_settings.widgets.cards import SettingCard, StatusBadge
from src.vitre_settings.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.services.system_info import system_info_service
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.i18n import _


class AboutView(QWidget):
    """
    About Artan Linux view: OS version, kernel, hardware specifications, developer credentials, and update checker.
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self._init_ui()

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        tokens = get_theme_tokens(self.theme)
        stats = system_info_service.get_stats()

        # 1. Artan Linux Banner Card
        self.banner = QFrame()
        self.banner.setObjectName("aboutBanner")
        self.banner.setStyleSheet(f"""
            QFrame#aboutBanner {{
                background: {tokens['banner_bg']};
                border: 1px solid {tokens['banner_border']};
                border-radius: 12px;
            }}
        """)
        b_layout = QHBoxLayout(self.banner)
        b_layout.setContentsMargins(18, 18, 18, 18)
        b_layout.setSpacing(16)
        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(48, 48)
        self.icon_lbl.setStyleSheet(f"""
            QLabel {{
                background: {tokens['banner_icon_bg']};
                border: none;
                border-radius: 10px;
            }}
        """)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("info", tokens['banner_icon_fg'], 26))
        b_layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)
        self.title_lbl = QLabel(_("About Artan Linux"))
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        b_layout.addWidget(self.title_lbl, 0, Qt.AlignVCenter)
        b_layout.addStretch(1)
        layout.addWidget(self.banner)

        # 2. Operating System & Software Info
        self.sec_os = QLabel("İşletim Sistemi ve Masaüstü Yazılımları")
        self.sec_os.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_os)

        card_os = SettingCard(theme=self.theme)
        os_grid = QGridLayout()
        os_grid.setSpacing(10)
        os_data = [
            ("İşletim Sistemi:", stats.get("os_name", "Artan GNU/Linux 1.0 (x86_64)")),
            ("Taban Dağıtım:", "Debian GNU/Linux 12 (Bookworm)"),
            ("Pencere Yöneticisi:", "Labwc (Wayland Compositor)"),
            ("Masaüstü Kabuğu:", "Vitre Shell (Native Qt6 / PySide6)"),
            ("Linux Çekirdeği:", stats.get("kernel", "6.18.33-linos-amd64")),
            ("Çalışma Süresi (Uptime):", stats.get("uptime", "4s 12dk")),
        ]
        for idx, (label, val) in enumerate(os_data):
            row = idx // 2
            col = (idx % 2) * 2
            lbl = QLabel(f"<b>{label}</b>")
            lbl.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
            v = QLabel(val)
            v.setStyleSheet(f"font-size: 12px; color: {tokens['text_main']}; background: transparent; border: none;")
            os_grid.addWidget(lbl, row, col)
            os_grid.addWidget(v, row, col + 1)
        card_os.add_widget(self._wrap_layout(os_grid))
        layout.addWidget(card_os)

        # 3. Hardware Specifications
        self.sec_hw = QLabel("Donanım ve Sistem Özellikleri")
        self.sec_hw.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_hw)

        card_hw = SettingCard(theme=self.theme)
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
            lbl.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
            v = QLabel(val)
            v.setStyleSheet(f"font-size: 12px; color: {tokens['text_main']}; background: transparent; border: none;")
            hw_grid.addWidget(lbl, row, col)
            hw_grid.addWidget(v, row, col + 1)
        card_hw.add_widget(self._wrap_layout(hw_grid))
        layout.addWidget(card_hw)

        # 4. Developer and Legal Credits
        self.sec_dev = QLabel("Geliştirici ve Telif Hakları")
        self.sec_dev.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_dev)

        card_dev = SettingCard(theme=self.theme)
        dev_layout = QHBoxLayout()
        dev_layout.setContentsMargins(4, 4, 4, 4)

        dev_info = QVBoxLayout()
        dev_info.setSpacing(2)
        dev_t = QLabel("Geliştirici: <b>Onur Kol</b> (Artan Linux Türkiye Projesi)")
        dev_t.setStyleSheet(f"font-size: 12.5px; color: {tokens['text_main']}; background: transparent; border: none;")
        dev_l = QLabel("Artan Linux açık kaynak kodlu ve GNU Genel Kamu Lisansı v3.0 (GPL-3.0) ile dağıtılmaktadır.")
        dev_l.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        dev_info.addWidget(dev_t)
        dev_info.addWidget(dev_l)
        dev_layout.addLayout(dev_info, 1)

        self.btn_report = QPushButton("  Sistem Raporu Oluştur")
        self.btn_report.setStyleSheet(f"""
            QPushButton {{
                background: {tokens['btn_bg']};
                border: 1px solid {tokens['btn_border']};
                color: {tokens['btn_text']};
                padding: 6px 12px;
                border-radius: 6px;
                font-size: 12.5px;
            }}
            QPushButton:hover {{
                background: {tokens['btn_hover_bg']};
                border-color: {tokens['btn_hover_border']};
                color: {tokens['btn_hover_text']};
            }}
        """)
        self.btn_report.setCursor(Qt.PointingHandCursor)
        self.btn_report.setIcon(SvgIconHelper.icon("file", tokens['btn_text'], 14))
        self.btn_report.setIconSize(QSize(14, 14))
        self.btn_report.clicked.connect(self._on_generate_report)
        dev_layout.addWidget(self.btn_report)

        card_dev.add_widget(self._wrap_layout(dev_layout))
        layout.addWidget(card_dev)

        # 5. Artificial Intelligence Notice (Yapay Zeka Bildirimi)
        self.sec_ai = QLabel("Yapay Zeka")
        self.sec_ai.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_ai)

        card_ai = SettingCard(theme=self.theme)
        ai_layout = QHBoxLayout()
        ai_layout.setContentsMargins(4, 4, 4, 4)
        ai_layout.setSpacing(12)

        ai_icon_lbl = QLabel()
        ai_icon_lbl.setFixedSize(36, 36)
        ai_icon_lbl.setStyleSheet(f"background: rgba(56, 189, 248, 0.12); border: 1px solid rgba(56, 189, 248, 0.25); border-radius: 8px;")
        ai_icon_lbl.setAlignment(Qt.AlignCenter)
        ai_icon_lbl.setPixmap(SvgIconHelper.pixmap("zap", "#38bdf8", 18))
        ai_layout.addWidget(ai_icon_lbl, 0, Qt.AlignVCenter)

        ai_info = QVBoxLayout()
        ai_info.setSpacing(2)
        ai_t = QLabel("<b>Yapay Zeka Modelleri</b>")
        ai_t.setStyleSheet(f"font-size: 12.5px; color: {tokens['text_main']}; background: transparent; border: none;")
        ai_desc = QLabel("Bu proje geliştirilme aşamasında yapay zeka modelleri kullanılmıştır.")
        ai_desc.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        ai_info.addWidget(ai_t)
        ai_info.addWidget(ai_desc)
        ai_layout.addLayout(ai_info, 1)

        card_ai.add_widget(self._wrap_layout(ai_layout))
        layout.addWidget(card_ai)

        layout.addStretch(1)

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self._init_ui()

    def _on_generate_report(self):
        try:
            report_path = system_info_service.generate_system_report()
            self.btn_report.setText("  Rapor Kaydedildi")
            self.btn_report.setIcon(SvgIconHelper.icon("check", "#10b981", 14))
            self.btn_report.setStyleSheet("background: rgba(16, 185, 129, 0.2); border: 1px solid #10b981; color: #10b981; padding: 6px 12px; border-radius: 6px; font-size: 12.5px; font-weight: 600;")
        except Exception as e:
            self.btn_report.setText("Hata")

