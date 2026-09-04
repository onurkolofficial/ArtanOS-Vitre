import os
import sys
from pathlib import Path

# Ensure project root is in sys.path
repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGridLayout, QFrame
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QPixmap, QColor

from src.vitre_shell.theme import Theme
from src.vitre_shell.core.config import config
from src.vitre_shell.qvitre.svgicons import SvgIconHelper, get_icon_for_file
from src.vitre_settings.views.home_view import HomeView
from src.vitre_settings.views.icons_view import IconsView
from src.vitre_files.file_model import FileInfo
from src.vitre_shell.widgets import DesktopShortcutItem

def run_verification():
    app = QApplication.instance() or QApplication(sys.argv)
    theme = Theme(config)

    out_dir = Path("C:/Users/onurk/.gemini/antigravity-ide/brain/72c42b96-d57b-4310-9101-b6c76323a403")
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Capture Settings Home View (Checking Simgeler button icon is white)
    home = HomeView(theme=theme)
    home.resize(800, 600)
    home.show()
    app.processEvents()
    home_pix = home.grab()
    home_path = out_dir / "verified_settings_home.png"
    home_pix.save(str(home_path))
    print(f"Saved: {home_path}")

    # 2. Capture Settings > Simgeler View (Checking redesigned showcase boxes)
    icons_view = IconsView(theme=theme)
    icons_view.resize(800, 650)
    icons_view.show()
    app.processEvents()
    icons_pix = icons_view.grab()
    icons_path = out_dir / "verified_settings_icons.png"
    icons_pix.save(str(icons_path))
    print(f"Saved: {icons_path}")

    # 3. Capture File Types & Desktop Terminal Shortcut Showcase
    test_widget = QWidget()
    test_widget.resize(820, 380)
    test_widget.setStyleSheet("background-color: #0b1120; border-radius: 12px;")
    t_layout = QVBoxLayout(test_widget)
    t_layout.setContentsMargins(20, 20, 20, 20)
    t_layout.setSpacing(16)

    title = QLabel("Artan Linux — Dosya Türleri ve Masaüstü Kısayolları Doğrulaması")
    title.setStyleSheet("color: #38bdf8; font-size: 16px; font-weight: bold;")
    t_layout.addWidget(title)

    grid = QGridLayout()
    grid.setSpacing(14)

    # Test file paths
    sample_files = [
        ("vitre-terminal.desktop", "Terminal (Kısayol)"),
        ("belge.pdf", "PDF Belgesi"),
        ("rapor.docx", "Word Belgesi"),
        ("tablo.xlsx", "Excel Tablosu"),
        ("sunum.pptx", "PowerPoint"),
        ("script.py", "Python Kodu"),
        ("notlar.txt", "Metin Belgesi"),
        ("veri.bin", "Düz / Boş Dosya"),
    ]

    for idx, (fname, desc) in enumerate(sample_files):
        row = idx // 4
        col = idx % 4

        card = QFrame()
        card.setFixedSize(175, 110)
        card.setStyleSheet("""
            QFrame {
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.09);
                border-radius: 10px;
            }
        """)
        c_layout = QVBoxLayout(card)
        c_layout.setAlignment(Qt.AlignCenter)
        c_layout.setSpacing(6)

        icon_name = get_icon_for_file(fname)
        icon_col = SvgIconHelper.get_theme_color(icon_name, "#38bdf8")
        pix = SvgIconHelper.pixmap(icon_name, icon_col, 42)

        icon_lbl = QLabel()
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setPixmap(pix)
        c_layout.addWidget(icon_lbl)

        name_lbl = QLabel(fname)
        name_lbl.setStyleSheet("color: #ffffff; font-size: 12px; font-weight: 600;")
        name_lbl.setAlignment(Qt.AlignCenter)
        c_layout.addWidget(name_lbl)

        desc_lbl = QLabel(f"{desc} ({icon_name})")
        desc_lbl.setStyleSheet("color: #94a3b8; font-size: 10px;")
        desc_lbl.setAlignment(Qt.AlignCenter)
        c_layout.addWidget(desc_lbl)

        grid.addWidget(card, row, col)

    t_layout.addLayout(grid)
    test_widget.show()
    app.processEvents()
    showcase_pix = test_widget.grab()
    showcase_path = out_dir / "verified_file_and_terminal_icons.png"
    showcase_pix.save(str(showcase_path))
    print(f"Saved: {showcase_path}")

if __name__ == "__main__":
    run_verification()
