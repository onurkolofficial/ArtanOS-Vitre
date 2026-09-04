import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication, QWidget, QHBoxLayout, QLabel, QVBoxLayout
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtGui import QPixmap, QPainter
from PySide6.QtCore import Qt

app = QApplication(sys.argv)

SVGS = {
    "file_pdf": '''<svg viewBox="0 0 24 24">
        <path fill="#ef4444" fill-opacity="0.12" stroke="#ef4444" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
        <polyline points="14 2 14 8 20 8" fill="#ef4444" fill-opacity="0.25" stroke="#ef4444" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
        <rect x="4" y="11" width="16" height="7" rx="1.5" fill="#ef4444"/>
        <text x="12" y="16.3" font-family="sans-serif" font-size="5.2" font-weight="900" fill="#ffffff" text-anchor="middle" letter-spacing="0.5">PDF</text>
    </svg>''',
    "file_doc": '''<svg viewBox="0 0 24 24">
        <path fill="#2563eb" fill-opacity="0.12" stroke="#2563eb" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
        <polyline points="14 2 14 8 20 8" fill="#2563eb" fill-opacity="0.25" stroke="#2563eb" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
        <rect x="4" y="11" width="16" height="7" rx="1.5" fill="#2563eb"/>
        <text x="12" y="16.3" font-family="sans-serif" font-size="5.2" font-weight="900" fill="#ffffff" text-anchor="middle" letter-spacing="0.5">DOC</text>
    </svg>''',
    "file_sheet": '''<svg viewBox="0 0 24 24">
        <path fill="#10b981" fill-opacity="0.12" stroke="#10b981" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
        <polyline points="14 2 14 8 20 8" fill="#10b981" fill-opacity="0.25" stroke="#10b981" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
        <rect x="4" y="11" width="16" height="7" rx="1.5" fill="#10b981"/>
        <text x="12" y="16.3" font-family="sans-serif" font-size="5.2" font-weight="900" fill="#ffffff" text-anchor="middle" letter-spacing="0.5">XLS</text>
    </svg>''',
    "file_slide": '''<svg viewBox="0 0 24 24">
        <path fill="#f97316" fill-opacity="0.12" stroke="#f97316" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
        <polyline points="14 2 14 8 20 8" fill="#f97316" fill-opacity="0.25" stroke="#f97316" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
        <rect x="4" y="11" width="16" height="7" rx="1.5" fill="#f97316"/>
        <text x="12" y="16.3" font-family="sans-serif" font-size="5.2" font-weight="900" fill="#ffffff" text-anchor="middle" letter-spacing="0.5">PPT</text>
    </svg>''',
    "file_code": '''<svg viewBox="0 0 24 24">
        <path fill="#8b5cf6" fill-opacity="0.12" stroke="#8b5cf6" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
        <polyline points="14 2 14 8 20 8" fill="#8b5cf6" fill-opacity="0.25" stroke="#8b5cf6" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
        <rect x="4" y="11" width="16" height="7" rx="1.5" fill="#8b5cf6"/>
        <text x="12" y="16.3" font-family="sans-serif" font-size="5.2" font-weight="900" fill="#ffffff" text-anchor="middle" letter-spacing="0.5">&lt;/&gt;</text>
    </svg>''',
    "file_text": '''<svg viewBox="0 0 24 24">
        <path fill="#64748b" fill-opacity="0.12" stroke="#64748b" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
        <polyline points="14 2 14 8 20 8" fill="#64748b" fill-opacity="0.25" stroke="#64748b" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
        <line x1="8" y1="12" x2="16" y2="12" stroke="#64748b" stroke-width="1.8" stroke-linecap="round"/>
        <line x1="8" y1="15" x2="16" y2="15" stroke="#64748b" stroke-width="1.8" stroke-linecap="round"/>
        <line x1="8" y1="18" x2="13" y2="18" stroke="#64748b" stroke-width="1.8" stroke-linecap="round"/>
    </svg>''',
    "file_plain": '''<svg viewBox="0 0 24 24">
        <path fill="none" stroke="#94a3b8" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
        <polyline points="14 2 14 8 20 8" fill="#94a3b8" fill-opacity="0.15" stroke="#94a3b8" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
    </svg>''',
}

w = QWidget()
w.setStyleSheet("background: #0f172a;")
layout = QHBoxLayout(w)
layout.setSpacing(16)

for name, svg in SVGS.items():
    r = QSvgRenderer(svg.encode("utf-8"))
    pm = QPixmap(48, 48)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    r.render(p)
    p.end()

    col = QVBoxLayout()
    col.setAlignment(Qt.AlignCenter)
    lbl = QLabel()
    lbl.setPixmap(pm)
    txt = QLabel(name.replace("file_", "").upper())
    txt.setStyleSheet("color: #e2e8f0; font-size: 11px; font-weight: bold;")
    txt.setAlignment(Qt.AlignCenter)
    col.addWidget(lbl)
    col.addWidget(txt)
    layout.addLayout(col)

w.show()
app.processEvents()
pix = w.grab()
out = Path(r"C:\Users\onurk\.gemini\antigravity-ide\brain\72c42b96-d57b-4310-9101-b6c76323a403\scratch\file_icons_test.png")
pix.save(str(out), "PNG")
print("Saved:", out)
