"""
Verification script for Vitre Icons & Themes feature:
- Launches SettingsWindow navigated to 'icons' tab
- Captures screenshot of Settings > Simgeler page
- Demonstrates live switching between Vitre Modern, Vitre Neon, and Vitre Pastel
- Captures comparison composite of desktop shortcuts, file manager items, and dock buttons across the 3 themes
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QGridLayout
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor, QFont, QPainter, QBrush, QPen

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_settings.window import SettingsWindow
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.widgets import DesktopShortcutItem, DockAppButton
from src.vitre_shell.core.config import config
from src.vitre_shell.theme import Theme

SCRATCH_DIR = Path(r"C:\Users\onurk\.gemini\antigravity-ide\brain\72c42b96-d57b-4310-9101-b6c76323a403\scratch")
SCRATCH_DIR.mkdir(parents=True, exist_ok=True)


def capture_settings_icons_page():
    print("1. Capturing Settings > Simgeler view...")
    SvgIconHelper.set_theme("vitre-default")
    win = SettingsWindow(start_tab="icons")
    win.resize(980, 680)
    win.show()
    app.processEvents()

    # Wait / process layout
    for _ in range(5):
        app.processEvents()

    pix = win.grab()
    out_path = SCRATCH_DIR / "settings_icons_preview.png"
    pix.save(str(out_path), "PNG")
    print(f"Saved: {out_path} ({pix.width()}x{pix.height()})")
    win.close()
    app.processEvents()


def capture_theme_comparison():
    print("2. Generating Theme Comparison composite (Vitre Modern vs Neon vs Pastel)...")
    theme_obj = Theme(config)

    canvas = QWidget()
    canvas.setObjectName("themeComparison")
    canvas.setStyleSheet("QWidget#themeComparison { background: #0b0f19; }")
    canvas.resize(1020, 560)

    main_layout = QVBoxLayout(canvas)
    main_layout.setContentsMargins(24, 20, 24, 20)
    main_layout.setSpacing(16)

    title_lbl = QLabel("Vitre Icon Themes — Canlı Karşılaştırma Vitrini")
    title_lbl.setStyleSheet("color: #ffffff; font-size: 20px; font-weight: 800;")
    sub_lbl = QLabel("Masaüstü, Dosya Yöneticisi ve Dockbar'da anlık olarak değişen 3 Vitre simge teması")
    sub_lbl.setStyleSheet("color: #94a3b8; font-size: 13px;")
    main_layout.addWidget(title_lbl)
    main_layout.addWidget(sub_lbl)

    cols_layout = QHBoxLayout()
    cols_layout.setSpacing(16)

    themes = [
        ("vitre-default", "Vitre Modern", "#38bdf8", "Orijinal dengeli camgöbeği & rafine çizgiler"),
        ("vitre-neon", "Vitre Neon", "#00f5d4", "Fütüristik siber elektrik ışıltısı & yüksek kontrast"),
        ("vitre-pastel", "Vitre Pastel", "#fcd34d", "Sıcak bal sarısı, yumuşak nane & lavanta tonları")
    ]

    for tid, tname, accent, desc in themes:
        col_frame = QFrame()
        col_frame.setStyleSheet(f"""
            QFrame {{
                background: rgba(255, 255, 255, 0.03);
                border: 1.5px solid rgba(255, 255, 255, 0.10);
                border-radius: 14px;
            }}
        """)
        c_layout = QVBoxLayout(col_frame)
        c_layout.setContentsMargins(16, 16, 16, 16)
        c_layout.setSpacing(14)

        # Header
        hdr = QHBoxLayout()
        h_title = QLabel(tname)
        h_title.setStyleSheet(f"color: {accent}; font-size: 16px; font-weight: 800; background: transparent; border: none;")
        hdr.addWidget(h_title)
        hdr.addStretch(1)
        badge = QLabel(" AKTİF ")
        badge.setStyleSheet(f"background: {accent}22; color: {accent}; border: 1px solid {accent}55; border-radius: 6px; font-size: 10px; font-weight: bold; padding: 2px 6px;")
        hdr.addWidget(badge)
        c_layout.addLayout(hdr)

        d_lbl = QLabel(desc)
        d_lbl.setWordWrap(True)
        d_lbl.setStyleSheet("color: #64748b; font-size: 11px; background: transparent; border: none;")
        c_layout.addWidget(d_lbl)

        # 1. Desktop Shortcuts preview
        dt_title = QLabel("Masaüstü Simgeleri (Desktop)")
        dt_title.setStyleSheet("color: #e2e8f0; font-size: 12px; font-weight: 700; background: transparent; border: none; margin-top: 4px;")
        c_layout.addWidget(dt_title)

        dt_row = QHBoxLayout()
        dt_row.setSpacing(12)

        # Set theme temporarily to render shortcut icons
        SvgIconHelper.set_theme(tid)

        s1 = DesktopShortcutItem("Ev Klasörü", "home", "", theme=theme_obj)
        s2 = DesktopShortcutItem("Terminal", "terminal", "", theme=theme_obj)
        s3 = DesktopShortcutItem("Çöp Kutusu", "trash", "", theme=theme_obj)
        dt_row.addWidget(s1)
        dt_row.addWidget(s2)
        dt_row.addWidget(s3)
        c_layout.addLayout(dt_row)

        # 2. File Manager (Dosya Yöneticisi) types preview
        fm_title = QLabel("Dosya Türleri (Files)")
        fm_title.setStyleSheet("color: #e2e8f0; font-size: 12px; font-weight: 700; background: transparent; border: none; margin-top: 6px;")
        c_layout.addWidget(fm_title)

        fm_grid = QGridLayout()
        fm_grid.setSpacing(8)

        file_types = [
            ("folder", "Belgeler Klasörü"),
            ("file_image", "Manzara.png"),
            ("file_video", "Ders.mp4"),
            ("file_code", "app.py"),
            ("package", "arsiv.tar.gz"),
            ("volume_high", "Muzik.flac")
        ]

        for f_idx, (ic_name, f_label) in enumerate(file_types):
            row_box = QHBoxLayout()
            row_box.setSpacing(8)
            i_lbl = QLabel()
            i_col = SvgIconHelper.get_theme_color(ic_name, accent)
            i_lbl.setPixmap(SvgIconHelper.pixmap(ic_name, i_col, 22))
            i_lbl.setStyleSheet("background: transparent; border: none;")
            t_lbl = QLabel(f_label)
            t_lbl.setStyleSheet("color: #cbd5e1; font-size: 11.5px; background: transparent; border: none;")
            row_box.addWidget(i_lbl)
            row_box.addWidget(t_lbl, 1)

            fm_grid.addLayout(row_box, f_idx // 2, f_idx % 2)

        c_layout.addLayout(fm_grid)

        # 3. Dock Bar Buttons preview
        dock_title = QLabel("Dock Bar Butonları")
        dock_title.setStyleSheet("color: #e2e8f0; font-size: 12px; font-weight: 700; background: transparent; border: none; margin-top: 6px;")
        c_layout.addWidget(dock_title)

        dock_row = QHBoxLayout()
        dock_row.setSpacing(10)
        dock_row.setAlignment(Qt.AlignCenter)

        apps = [
            {"name": "Files", "exec": "vitre-files", "icon": "folder"},
            {"name": "Terminal", "exec": "vitre-terminal", "icon": "terminal"},
            {"name": "Store", "exec": "vitre-store", "icon": "store"},
            {"name": "Settings", "exec": "vitre-settings", "icon": "settings"},
        ]
        for a in apps:
            d_btn = DockAppButton(a, theme=theme_obj, icon_size=24)
            d_btn.setFixedSize(38, 38)
            dock_row.addWidget(d_btn)

        c_layout.addLayout(dock_row)
        c_layout.addStretch(1)

        cols_layout.addWidget(col_frame)

    main_layout.addLayout(cols_layout)

    canvas.show()
    app.processEvents()
    for _ in range(5):
        app.processEvents()

    pix = canvas.grab()
    out_path = SCRATCH_DIR / "icon_themes_comparison.png"
    pix.save(str(out_path), "PNG")
    print(f"Saved: {out_path} ({pix.width()}x{pix.height()})")
    canvas.close()
    app.processEvents()

    # Reset back to default
    SvgIconHelper.set_theme("vitre-default")


if __name__ == "__main__":
    capture_settings_icons_page()
    capture_theme_comparison()
    print("All captures completed successfully.")
