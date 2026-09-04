import sys
from PySide6.QtWidgets import QApplication
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtGui import QPixmap, QPainter, QImage

app = QApplication(sys.argv)
svg = b'''<svg viewBox="0 0 24 24">
<rect x="2" y="2" width="20" height="20" fill="red"/>
<text x="12" y="15" font-size="8" fill="white" font-weight="bold" text-anchor="middle">PDF</text>
</svg>'''
r = QSvgRenderer(svg)
pm = QPixmap(48, 48)
pm.fill()
p = QPainter(pm)
r.render(p)
p.end()
print("Success! Pixmap is valid:", not pm.isNull(), "width:", pm.width())
