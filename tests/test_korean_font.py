import os
from pathlib import Path
from PySide6.QtGui import QFont, QFontDatabase, QImage, QPainter, QColor, QFontMetrics
from PySide6.QtWidgets import QApplication, QLabel
import sys

app = QApplication.instance() or QApplication(sys.argv)

DEFAULT_FONT_STACK = [
    'Inter',
    'Noto Sans CJK KR', 'NanumGothic', 'Malgun Gothic', 'Apple SD Gothic Neo',
    'Noto Sans CJK SC', 'Microsoft YaHei',
    'Noto Sans CJK JP', 'Meiryo',
    'Noto Sans Arabic', 'Segoe UI', 'Tahoma',
    'Ubuntu', 'DejaVu Sans', 'sans-serif'
]

candidate_paths = [
    Path('/mnt/c/Windows/Fonts/malgun.ttf'),
    Path('/mnt/c/Windows/Fonts/msyh.ttc'),
    Path('C:/Windows/Fonts/malgun.ttf'),
]
for p in candidate_paths:
    if p.is_file():
        QFontDatabase.addApplicationFont(str(p))

font = QFont()
font.setFamilies(DEFAULT_FONT_STACK)
font.setPointSize(10)
app.setFont(font)

font_css = ', '.join([f'"{f}"' if ' ' in f else f for f in DEFAULT_FONT_STACK])
app.setStyleSheet(f'QWidget {{ font-family: {font_css}; font-size: 13px; }}')

lbl = QLabel('Vitre 설정 - 제어 센터 (한국어)')
lbl.resize(320, 48)
img = QImage(320, 48, QImage.Format.Format_ARGB32)
img.fill(QColor('white'))
lbl.render(img)
out_path = '/tmp/korean_rendered_app.png' if os.name != 'nt' else 'korean_rendered_app.png'
img.save(out_path)
print('Rendered image size:', os.path.getsize(out_path))
