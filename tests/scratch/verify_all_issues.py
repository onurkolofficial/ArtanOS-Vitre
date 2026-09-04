import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QPixmap, QColor

from src.vitre_shell.qvitre.svgicons import SvgIconHelper, get_icon_for_file
from src.vitre_files.file_model import FileInfo
from src.vitre_shell.widgets import DesktopShortcutItem, DesktopShortcutsLayer

def main():
    app = QApplication.instance() or QApplication(sys.argv)

    # 1. Test FileInfo resolution
    test_filenames = [
        "New Doc.docx",
        "New JPG.jpg",
        "New PDF.pdf",
        "New Sound.mp3",
        "New Text.txt",
        "New Video.mp4"
    ]

    print("=== 1. Testing FileInfo icon resolution ===")
    for fname in test_filenames:
        p = Path(fname)
        fi = FileInfo(p)
        print(f"  {fname:<16} -> icon_name: {fi.icon_name:<12} file_type: {fi.file_type}")
        assert fi.icon_name != "file_plus", f"Failed: {fname} resolved to file_plus!"

    # 2. Test desktop shortcuts layer and items under all themes
    themes = ["vitre-default", "vitre-neon", "vitre-pastel", "system:Adwaita"]
    test_items = [
        ("Klasör", "folder", Path("C:/Users/test/Documents")),
        ("Metin", "file_text", Path("C:/Users/test/Notlar.txt")),
        ("PDF Belgesi", "file_pdf", Path("C:/Users/test/Rapor.pdf")),
        ("Word Belgesi", "file_doc", Path("C:/Users/test/Tez.docx")),
        ("Resim", "image", Path("C:/Users/test/Manzara.jpg")),
        ("Uçbirim", "terminal", Path("C:/Users/test/vitre-terminal.desktop")),
    ]

    print("\n=== 2. Testing SvgIconHelper.pixmap rendering across themes ===")
    for t in themes:
        SvgIconHelper.set_theme(t)
        print(f"Theme: {t}")
        for name, ic_key, path in test_items:
            col = SvgIconHelper.get_theme_color(ic_key, "#38bdf8")
            pm = SvgIconHelper.pixmap(ic_key, col, 44)
            assert not pm.isNull(), f"Pixmap is null for {ic_key} in {t}!"
            assert pm.width() == 44 and pm.height() == 44, f"Invalid size {pm.size()} for {ic_key} in {t}!"
            print(f"  {ic_key:<12} -> OK (44x44, color: {col})")

    # 3. Create visual inspection widget showing file manager icons and desktop items across themes
    root = QWidget()
    root.setWindowTitle("Vitre Icon Verification (File Manager & Desktop Across Themes)")
    root.setStyleSheet("background: #0b1329; color: #ffffff;")
    root_lay = QVBoxLayout(root)
    root_lay.setContentsMargins(20, 20, 20, 20)
    root_lay.setSpacing(16)

    title = QLabel("Vitre Simge Sistemi Doğrulama: Dosya Uzantıları, Masaüstü ve Adwaita")
    title.setStyleSheet("font-size: 16px; font-weight: bold; color: #38bdf8;")
    root_lay.addWidget(title)

    # Row 1: File Manager files
    fm_box = QFrame()
    fm_box.setStyleSheet("background: rgba(15, 23, 42, 0.7); border: 1px solid #1e293b; border-radius: 10px; padding: 10px;")
    fm_lay = QVBoxLayout(fm_box)
    fm_title = QLabel("1. Dosya Yöneticisi Görünümü (Uzantıya Göre Rozet ve Simgeler)")
    fm_title.setStyleSheet("font-weight: 700; color: #e2e8f0; font-size: 13px;")
    fm_lay.addWidget(fm_title)

    fm_row = QHBoxLayout()
    fm_row.setSpacing(12)
    for fname in test_filenames:
        fi = FileInfo(Path(fname))
        col_box = QVBoxLayout()
        col_box.setAlignment(Qt.AlignCenter)
        
        icon_lbl = QLabel()
        icon_lbl.setAlignment(Qt.AlignCenter)
        col = SvgIconHelper.get_theme_color(fi.icon_name, "#38bdf8")
        icon_lbl.setPixmap(SvgIconHelper.pixmap(fi.icon_name, col, 44))
        
        name_lbl = QLabel(fname)
        name_lbl.setAlignment(Qt.AlignCenter)
        name_lbl.setStyleSheet("font-size: 11px; font-weight: 600; color: #e2e8f0;")
        
        type_lbl = QLabel(fi.file_type)
        type_lbl.setAlignment(Qt.AlignCenter)
        type_lbl.setStyleSheet("font-size: 10px; color: #94a3b8;")
        
        col_box.addWidget(icon_lbl)
        col_box.addWidget(name_lbl)
        col_box.addWidget(type_lbl)
        fm_row.addLayout(col_box)
    fm_lay.addLayout(fm_row)
    root_lay.addWidget(fm_box)

    # Row 2: Desktop icons comparison across 4 themes
    dt_box = QFrame()
    dt_box.setStyleSheet("background: rgba(15, 23, 42, 0.7); border: 1px solid #1e293b; border-radius: 10px; padding: 10px;")
    dt_lay = QVBoxLayout(dt_box)
    dt_title = QLabel("2 & 3. Masaüstü Simgeleri ve Adwaita Sistem Teması (4 Tema Karşılaştırması)")
    dt_title.setStyleSheet("font-weight: 700; color: #e2e8f0; font-size: 13px;")
    dt_lay.addWidget(dt_title)

    grid_lay = QHBoxLayout()
    grid_lay.setSpacing(16)

    for tid in themes:
        theme_col_box = QVBoxLayout()
        tdata = SvgIconHelper.get_theme_data(tid)
        t_header = QLabel(f"{tdata['name']}")
        t_header.setStyleSheet(f"font-size: 12px; font-weight: bold; color: {tdata.get('accent', '#38bdf8')}; border-bottom: 1px solid rgba(255,255,255,0.1); padding-bottom: 4px;")
        theme_col_box.addWidget(t_header)

        SvgIconHelper.set_theme(tid)
        for name, ic_key, path in test_items:
            item_row = QHBoxLayout()
            item_row.setSpacing(8)
            
            ic_lbl = QLabel()
            ic_lbl.setFixedSize(28, 28)
            ic_lbl.setAlignment(Qt.AlignCenter)
            col = SvgIconHelper.get_theme_color(ic_key, "#38bdf8")
            ic_lbl.setPixmap(SvgIconHelper.pixmap(ic_key, col, 24))
            
            lbl = QLabel(name)
            lbl.setStyleSheet("font-size: 11px; color: #f1f5f9;")
            
            item_row.addWidget(ic_lbl)
            item_row.addWidget(lbl)
            item_row.addStretch(1)
            theme_col_box.addLayout(item_row)
        
        grid_lay.addLayout(theme_col_box)
    dt_lay.addLayout(grid_lay)
    root_lay.addWidget(dt_box)

    root.resize(880, 560)
    root.show()

    # Capture visual screenshot to artifact scratch directory
    out_png = Path("C:/Users/onurk/.gemini/antigravity-ide/brain/72c42b96-d57b-4310-9101-b6c76323a403/scratch/verify_all_issues.png")
    out_png.parent.mkdir(parents=True, exist_ok=True)
    pix = root.grab()
    pix.save(str(out_png))
    print(f"\nSaved visual artifact to: {out_png}")
    print("All tests passed successfully!")

if __name__ == "__main__":
    main()
