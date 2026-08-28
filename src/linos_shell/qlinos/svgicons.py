"""
QLinOS SvgIconHelper — pixel-crisp vector icons

Provides dynamic theme-colored SVGs and QPainter fallbacks.
"""

from PySide6.QtGui import QPixmap, QIcon, QPainter, QPainterPath, QColor, QPen, QBrush
from PySide6.QtCore import Qt, QPointF, QRectF

try:
    from PySide6.QtSvg import QSvgRenderer
    HAS_SVG = True
except ImportError:
    HAS_SVG = False


class SvgIconHelper:
    """Renders pixel-crisp vector icons dynamically styled with theme colors."""

    SVGS = {
        "linos": '<svg viewBox="0 0 24 24"><path fill="{fill}" d="M12 2L2 19.5h20L12 2zm0 4l6.5 11.5h-13L12 6z"/></svg>',
        "home": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "network": '<svg viewBox="0 0 24 24"><rect width="6" height="6" x="2" y="2" rx="1" fill="none" stroke="{stroke}" stroke-width="2"/><rect width="6" height="6" x="16" y="2" rx="1" fill="none" stroke="{stroke}" stroke-width="2"/><rect width="6" height="6" x="9" y="16" rx="1" fill="none" stroke="{stroke}" stroke-width="2"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" d="M5 8v3a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8M12 13v3"/></svg>',
        "chevron_up": '<svg viewBox="0 0 24 24"><polyline points="18 15 12 9 6 15" fill="none" stroke="{stroke}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "chevron_down": '<svg viewBox="0 0 24 24"><polyline points="6 9 12 15 18 9" fill="none" stroke="{stroke}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "bell": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"></path><path fill="none" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M13.73 21a2 2 0 0 1-3.46 0"></path></svg>',
        "wifi": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M5 12.55a11 11 0 0 1 14.08 0"></path><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M1.42 9a16 16 0 0 1 21.16 0"></path><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M8.53 16.11a6 6 0 0 1 6.95 0"></path><circle cx="12" cy="20" r="1" fill="{stroke}"></circle></svg>',
        "wifi_off": '<svg viewBox="0 0 24 24"><line x1="1" y1="1" x2="23" y2="23" stroke="{stroke}" stroke-width="2" stroke-linecap="round"></line><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" d="M16.72 11.06A10.94 10.94 0 0 1 19.08 12.55M5 12.55a10.94 10.94 0 0 1 5.17-2.39M10.71 5.05A16 16 0 0 1 22.58 9M1.42 9a15.91 15.91 0 0 1 4.7-2.88M8.53 16.11a6 6 0 0 1 6.95 0"></path><circle cx="12" cy="20" r="1" fill="{stroke}"></circle></svg>',
        "bluetooth": '<svg viewBox="0 0 24 24"><polyline points="6.5 6.5 17.5 17.5 12 23 12 1 17.5 6.5 6.5 17.5" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "volume_high": '<svg viewBox="0 0 24 24"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"></polygon><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M19.07 4.93a10 10 0 0 1 0 14.14M15.54 8.46a5 5 0 0 1 0 7.07"></path></svg>',
        "volume_low": '<svg viewBox="0 0 24 24"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"></polygon><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M15.54 8.46a5 5 0 0 1 0 7.07"></path></svg>',
        "volume_mute": '<svg viewBox="0 0 24 24"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"></polygon><line x1="23" y1="9" x2="17" y2="15" stroke="{stroke}" stroke-width="2" stroke-linecap="round"></line><line x1="17" y1="9" x2="23" y2="15" stroke="{stroke}" stroke-width="2" stroke-linecap="round"></line></svg>',
        "battery": '<svg viewBox="0 0 24 24"><rect x="2" y="6" width="16" height="12" rx="2" ry="2" fill="none" stroke="{stroke}" stroke-width="2"></rect><line x1="21" y1="10" x2="21" y2="14" stroke="{stroke}" stroke-width="2" stroke-linecap="round"></line></svg>',
        "power": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" d="M18.36 6.64a9 9 0 1 1-12.73 0"></path><line x1="12" y1="2" x2="12" y2="12" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round"></line></svg>',
        "airplane": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M17.8 19.2 16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.3c.4-.2.6-.6.5-1.1z"/></svg>',
        "moon": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/></svg>',
        "sun": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="4" fill="none" stroke="{stroke}" stroke-width="2"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>',
        "leaf": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10Z"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12"/></svg>',
        "dark_mode": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9" fill="none" stroke="{stroke}" stroke-width="2"/><path fill="{fill}" d="M12 3a9 9 0 0 0 0 18V3z"/></svg>',
        "hotspot": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M5 12.55a11 11 0 0 1 14.08 0M1.42 9a16 16 0 0 1 21.16 0"/><circle cx="12" cy="18" r="2" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/></svg>',
        "screen_mirror": '<svg viewBox="0 0 24 24"><rect width="20" height="14" x="2" y="3" rx="2" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="8" x2="16" y1="21" y2="21" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="12" x2="12" y1="17" y2="21" stroke="{stroke}" stroke-width="2"/></svg>',
        "display": '<svg viewBox="0 0 24 24"><rect width="20" height="14" x="2" y="3" rx="2" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="8" x2="16" y1="21" y2="21" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="12" x2="12" y1="17" y2="21" stroke="{stroke}" stroke-width="2"/></svg>',
        "record": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9" fill="none" stroke="{stroke}" stroke-width="2"/><circle cx="12" cy="12" r="4" fill="{fill}" stroke="{stroke}" stroke-width="1"/></svg>',
        "screenshot": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z"/><circle cx="12" cy="13" r="3" fill="none" stroke="{stroke}" stroke-width="2"/></svg>',
        "folder_plus": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/><line x1="12" y1="11" x2="12" y2="17" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="9" y1="14" x2="15" y2="14" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "file_plus": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="12" y1="18" x2="12" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="9" y1="15" x2="15" y2="15" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "store": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4z"/><line x1="3" y1="6" x2="21" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M16 10a4 4 0 0 1-8 0"/></svg>',
        "settings": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3" fill="none" stroke="{stroke}" stroke-width="2"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>',
        "image": '<svg viewBox="0 0 24 24"><rect width="18" height="18" x="3" y="3" rx="2" ry="2" fill="none" stroke="{stroke}" stroke-width="2"/><circle cx="9" cy="9" r="2" fill="none" stroke="{stroke}" stroke-width="2"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/></svg>',
        "terminal": '<svg viewBox="0 0 24 24"><polyline points="4 17 10 11 4 5" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="12" y1="19" x2="20" y2="19" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "folder": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>',
        "palette": '<svg viewBox="0 0 24 24"><circle cx="13.5" cy="6.5" r=".5" fill="{fill}"/><circle cx="17.5" cy="10.5" r=".5" fill="{fill}"/><circle cx="8.5" cy="7.5" r=".5" fill="{fill}"/><circle cx="6.5" cy="12.5" r=".5" fill="{fill}"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.926 0 1.648-.746 1.648-1.688 0-.437-.18-.835-.437-1.125-.29-.289-.438-.652-.438-1.125a1.64 1.64 0 0 1 1.668-1.668h1.996c3.051 0 5.563-2.512 5.563-5.563C22 6.5 17.5 2 12 2Z"/></svg>',
        "layout": '<svg viewBox="0 0 24 24"><rect width="18" height="18" x="3" y="3" rx="2" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="3" y1="15" x2="21" y2="15" stroke="{stroke}" stroke-width="2"/></svg>',
        "sliders": '<svg viewBox="0 0 24 24"><line x1="4" y1="21" x2="4" y2="14" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="4" y1="10" x2="4" y2="3" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="12" y1="21" x2="12" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="12" y1="8" x2="12" y2="3" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="20" y1="21" x2="20" y2="16" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="20" y1="12" x2="20" y2="3" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="1" y1="14" x2="7" y2="14" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="9" y1="8" x2="15" y2="8" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="17" y1="16" x2="23" y2="16" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "language": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="2" y1="12" x2="22" y2="12" stroke="{stroke}" stroke-width="2"/><path fill="none" stroke="{stroke}" stroke-width="2" d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>',
        "clock": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" fill="none" stroke="{stroke}" stroke-width="2"/><polyline points="12 6 12 12 16 14" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "info": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="12" y1="16" x2="12" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><circle cx="12" cy="8" r="1" fill="{fill}" stroke="{stroke}" stroke-width="1"/></svg>',
        "search": '<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="8" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="21" y1="21" x2="16.65" y2="16.65" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "play": '<svg viewBox="0 0 24 24"><polygon points="5 3 19 12 5 21 5 3" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "trash": '<svg viewBox="0 0 24 24"><polyline points="3 6 5 6 21 6" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><line x1="10" y1="11" x2="10" y2="17" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="14" y1="11" x2="14" y2="17" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "lock": '<svg viewBox="0 0 24 24"><rect width="18" height="11" x="3" y="11" rx="2" ry="2" fill="none" stroke="{stroke}" stroke-width="2"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>',
        "log_out": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="21" y1="12" x2="9" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "refresh": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M21.5 2v6h-6M21.34 15.57a10 10 0 1 1-.57-8.38l5.67-5.67"/></svg>',
        "window_minimize": '<svg viewBox="0 0 24 24"><line x1="5" y1="14" x2="19" y2="14" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round"/></svg>',
        "window_maximize": '<svg viewBox="0 0 24 24"><rect width="14" height="14" x="5" y="5" rx="2" fill="none" stroke="{stroke}" stroke-width="2"/></svg>',
        "window_close": '<svg viewBox="0 0 24 24"><line x1="18" y1="6" x2="6" y2="18" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="6" y1="6" x2="18" y2="18" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
    }

    @classmethod
    def pixmap(cls, name: str, color: str = "#ffffff", size: int = 16) -> QPixmap:
        if HAS_SVG and name in cls.SVGS:
            raw_svg = cls.SVGS[name]
            svg_content = raw_svg.replace("{fill}", color).replace("{stroke}", color).encode("utf-8")
            renderer = QSvgRenderer(svg_content)
            pixmap = QPixmap(size, size)
            pixmap.fill(Qt.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.Antialiasing)
            renderer.render(painter)
            painter.end()
            return pixmap

        # Pure QPainterPath vector fallback
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.transparent)
        p = QPainter(pixmap)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        c = QColor(color)
        scale = size / 24.0

        if name == "linos":
            path = QPainterPath()
            path.moveTo(12 * scale, 2 * scale)
            path.lineTo(2 * scale, 19.5 * scale)
            path.lineTo(22 * scale, 19.5 * scale)
            path.closeSubpath()
            path.moveTo(12 * scale, 6 * scale)
            path.lineTo(18.5 * scale, 17.5 * scale)
            path.lineTo(5.5 * scale, 17.5 * scale)
            path.closeSubpath()
            path.setFillRule(Qt.OddEvenFill)
            p.setBrush(QBrush(c))
            p.setPen(Qt.NoPen)
            p.drawPath(path)
        elif name == "home":
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawLine(QPointF(3 * scale, 9 * scale), QPointF(12 * scale, 2 * scale))
            p.drawLine(QPointF(12 * scale, 2 * scale), QPointF(21 * scale, 9 * scale))
            p.drawRect(QRectF(5 * scale, 9 * scale), 14 * scale, 13 * scale)
        elif name in ("chevron_up", "chevron_down"):
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            if name == "chevron_up":
                p.drawLine(QPointF(4 * scale, 14 * scale), QPointF(12 * scale, 8 * scale))
                p.drawLine(QPointF(12 * scale, 8 * scale), QPointF(20 * scale, 14 * scale))
            else:
                p.drawLine(QPointF(4 * scale, 10 * scale), QPointF(12 * scale, 16 * scale))
                p.drawLine(QPointF(12 * scale, 16 * scale), QPointF(20 * scale, 10 * scale))
        elif name == "window_close":
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawLine(QPointF(6 * scale, 6 * scale), QPointF(18 * scale, 18 * scale))
            p.drawLine(QPointF(18 * scale, 6 * scale), QPointF(6 * scale, 18 * scale))
        elif name == "window_minimize":
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawLine(QPointF(5 * scale, 14 * scale), QPointF(19 * scale, 14 * scale))
        elif name == "window_maximize":
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawRoundedRect(QRectF(5 * scale, 5 * scale, 14 * scale, 14 * scale), 2 * scale, 2 * scale)
        else:
            p.setPen(QPen(c, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawEllipse(QRectF(4 * scale, 4 * scale, 16 * scale, 16 * scale))

        p.end()
        return pixmap

    @classmethod
    def icon(cls, name: str, color: str = "#ffffff", size: int = 16) -> QIcon:
        return QIcon(cls.pixmap(name, color, size))


__all__ = ["SvgIconHelper", "HAS_SVG"]
