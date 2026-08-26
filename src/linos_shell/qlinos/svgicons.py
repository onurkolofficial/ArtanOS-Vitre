"""
QLinOS SvgIconHelper — pixel-crisp vector icons

Taşındı: src/linos_shell/widgets.py → src/linos_shell/qlinos/svgicons.py
Geriye dönük uyumluluk için widgets.py bu modülü re-export eder.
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
        "record": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9" fill="none" stroke="{stroke}" stroke-width="2"/><circle cx="12" cy="12" r="4" fill="{fill}" stroke="{stroke}" stroke-width="1"/></svg>',
        "screenshot": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z"/><circle cx="12" cy="13" r="3" fill="none" stroke="{stroke}" stroke-width="2"/></svg>',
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
        elif name in ("chevron_up", "chevron_down"):
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            if name == "chevron_up":
                p.drawLine(QPointF(4 * scale, 14 * scale), QPointF(12 * scale, 8 * scale))
                p.drawLine(QPointF(12 * scale, 8 * scale), QPointF(20 * scale, 14 * scale))
            else:
                p.drawLine(QPointF(4 * scale, 10 * scale), QPointF(12 * scale, 16 * scale))
                p.drawLine(QPointF(12 * scale, 16 * scale), QPointF(20 * scale, 10 * scale))
        elif name == "bell":
            p.setPen(QPen(c, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(6 * scale, 4 * scale, 12 * scale, 12 * scale), 0, 180 * 16)
            p.drawLine(QPointF(4 * scale, 17 * scale), QPointF(20 * scale, 17 * scale))
            p.drawLine(QPointF(10 * scale, 17 * scale), QPointF(10 * scale, 20 * scale))
        elif name.startswith("volume"):
            p.setPen(QPen(c, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            speaker = QPainterPath()
            speaker.moveTo(10 * scale, 6 * scale)
            speaker.lineTo(6 * scale, 9 * scale)
            speaker.lineTo(3 * scale, 9 * scale)
            speaker.lineTo(3 * scale, 15 * scale)
            speaker.lineTo(6 * scale, 15 * scale)
            speaker.lineTo(10 * scale, 18 * scale)
            speaker.closeSubpath()
            p.setBrush(QBrush(c))
            p.drawPath(speaker)
            if name == "volume_high":
                p.setBrush(Qt.NoBrush)
                p.drawArc(QRectF(8 * scale, 6 * scale, 10 * scale, 12 * scale), -45 * 16, 90 * 16)
            elif name == "volume_mute":
                p.drawLine(QPointF(14 * scale, 9 * scale), QPointF(20 * scale, 15 * scale))
                p.drawLine(QPointF(20 * scale, 9 * scale), QPointF(14 * scale, 15 * scale))
        elif name == "battery":
            p.setPen(QPen(c, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawRoundedRect(QRectF(2 * scale, 6 * scale, 16 * scale, 12 * scale), 2 * scale, 2 * scale)
            p.drawLine(QPointF(20 * scale, 10 * scale), QPointF(20 * scale, 14 * scale))
        elif name == "power":
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawArc(QRectF(4 * scale, 4 * scale, 16 * scale, 16 * scale), 45 * 16, 270 * 16)
            p.drawLine(QPointF(12 * scale, 2 * scale), QPointF(12 * scale, 11 * scale))
        else:
            p.setPen(QPen(c, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawEllipse(QRectF(4 * scale, 4 * scale, 16 * scale, 16 * scale))

        p.end()
        return pixmap

    @classmethod
    def icon(cls, name: str, color: str = "#ffffff", size: int = 16) -> QIcon:
        return QIcon(cls.pixmap(name, color, size))


__all__ = ["SvgIconHelper", "HAS_SVG"]
