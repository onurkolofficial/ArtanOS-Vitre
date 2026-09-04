import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication, QWidget, QHBoxLayout, QLabel, QVBoxLayout, QFrame
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtGui import QPixmap, QPainter
from PySide6.QtCore import Qt

app = QApplication(sys.argv)

def hex_to_rgba(hex_str: str, alpha: float) -> str:
    hex_str = hex_str.lstrip("#")
    if len(hex_str) == 3:
        hex_str = "".join(c * 2 for c in hex_str)
    if len(hex_str) >= 6:
        r = int(hex_str[0:2], 16)
        g = int(hex_str[2:4], 16)
        b = int(hex_str[4:6], 16)
        return f"rgba({r}, {g}, {b}, {alpha})"
    return f"rgba(56, 189, 248, {alpha})"

SHOWCASE_SVGS = {
    "folder": (
        '''<svg viewBox="0 0 24 24">
            <path fill="{fill}" fill-opacity="0.25" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M2 6a2 2 0 0 1 2-2h4.5l2 2H20a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V6z"/>
            <path fill="{fill}" fill-opacity="0.45" stroke="{stroke}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" d="M2 10h20v8a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2v-8z"/>
        </svg>''',
        "#38bdf8", "Klasör"
    ),
    "image": (
        '''<svg viewBox="0 0 24 24">
            <rect width="18" height="18" x="3" y="3" rx="3" fill="{fill}" fill-opacity="0.2" stroke="{stroke}" stroke-width="1.8"/>
            <circle cx="8.5" cy="8.5" r="2" fill="{fill}"/>
            <path fill="{fill}" fill-opacity="0.6" stroke="{stroke}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" d="m21 15-4.5-4.5a2 2 0 0 0-2.8 0L5 19.5"/>
        </svg>''',
        "#a855f7", "Resim"
    ),
    "video": (
        '''<svg viewBox="0 0 24 24">
            <rect x="2" y="5" width="13" height="14" rx="2.5" fill="{fill}" fill-opacity="0.25" stroke="{stroke}" stroke-width="1.8"/>
            <polygon points="15 10 21 6 21 18 15 14" fill="{fill}" fill-opacity="0.8" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
            <circle cx="8.5" cy="12" r="2.5" fill="{stroke}"/>
        </svg>''',
        "#f43f5e", "Video"
    ),
    "volume_high": (
        '''<svg viewBox="0 0 24 24">
            <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" fill="{fill}" fill-opacity="0.4" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
            <path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M15.5 8.5a5 5 0 0 1 0 7M19 5a9.5 9.5 0 0 1 0 14"/>
        </svg>''',
        "#10b981", "Ses"
    ),
    "package": (
        '''<svg viewBox="0 0 24 24">
            <path fill="{fill}" fill-opacity="0.2" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M12 2L3 7v10l9 5 9-5V7l-9-5z"/>
            <path fill="none" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M12 22V12M12 12L3 7M12 12l9-5"/>
            <polygon points="12 6.5 16 8.5 12 10.5 8 8.5" fill="{fill}" fill-opacity="0.6" stroke="{stroke}" stroke-width="1.2"/>
        </svg>''',
        "#f59e0b", "Arşiv"
    ),
    "file_code": (
        '''<svg viewBox="0 0 24 24">
            <path fill="{fill}" fill-opacity="0.12" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
            <polyline points="14 2 14 8 20 8" fill="{fill}" fill-opacity="0.25" stroke="{stroke}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
            <rect x="4" y="11" width="16" height="7" rx="1.5" fill="{fill}"/>
            <text x="12" y="16.3" font-family="sans-serif" font-size="5.2" font-weight="900" fill="#ffffff" text-anchor="middle" letter-spacing="0.5">&lt;/&gt;</text>
        </svg>''',
        "#60a5fa", "Kod"
    ),
    "terminal": (
        '''<svg viewBox="0 0 24 24">
            <rect x="2" y="3" width="20" height="18" rx="3" fill="#05101a" stroke="{stroke}" stroke-width="1.8"/>
            <polyline points="6 12 10 9 6 6" fill="none" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
            <line x1="12" y1="13" x2="17" y2="13" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round"/>
        </svg>''',
        "#38bdf8", "Terminal"
    ),
}

w = QWidget()
w.setStyleSheet("background: #0b0f19;")
w.resize(650, 150)
box = QFrame(w)
box.setStyleSheet("""
    QFrame#showcaseBox {
        background: rgba(255, 255, 255, 0.03);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 12px;
    }
""")
box.setObjectName("showcaseBox")
box.setGeometry(15, 15, 620, 115)

layout = QHBoxLayout(box)
layout.setContentsMargins(16, 12, 16, 12)
layout.setSpacing(18)

for name, (svg_tpl, col, label) in SHOWCASE_SVGS.items():
    svg = svg_tpl.replace("{fill}", col).replace("{stroke}", col)
    r = QSvgRenderer(svg.encode("utf-8"))
    pm = QPixmap(30, 30)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    r.render(p)
    p.end()

    item_col = QVBoxLayout()
    item_col.setAlignment(Qt.AlignCenter)
    item_col.setSpacing(6)

    tile = QFrame()
    tile.setFixedSize(48, 48)
    bg_col = hex_to_rgba(col, 0.12)
    border_col = hex_to_rgba(col, 0.35)
    tile.setStyleSheet(f"""
        QFrame {{
            background: {bg_col};
            border: 1.2px solid {border_col};
            border-radius: 12px;
        }}
    """)
    t_layout = QVBoxLayout(tile)
    t_layout.setContentsMargins(0, 0, 0, 0)
    lbl = QLabel()
    lbl.setAlignment(Qt.AlignCenter)
    lbl.setPixmap(pm)
    lbl.setStyleSheet("background: transparent; border: none;")
    t_layout.addWidget(lbl)

    cap = QLabel(label)
    cap.setAlignment(Qt.AlignCenter)
    cap.setStyleSheet("color: #94a3b8; font-size: 11px; font-weight: 600; background: transparent; border: none;")

    item_col.addWidget(tile)
    item_col.addWidget(cap)
    layout.addLayout(item_col)

w.show()
app.processEvents()
pix = w.grab()
out = Path(r"C:\Users\onurk\.gemini\antigravity-ide\brain\72c42b96-d57b-4310-9101-b6c76323a403\scratch\showcase_redesign_test.png")
pix.save(str(out), "PNG")
print("Saved:", out)
