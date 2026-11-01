#!/usr/bin/env python3
"""
Artan OS — XCursor Theme Generator
Generates XCursor cursor themes from PySide6 vector rendering.
Each theme+size combination gets its own directory (e.g. vitre_dark_24/).

Usage: python3 scripts/generate_xcursor_themes.py
"""
import os, sys, struct
from pathlib import Path
from typing import Dict, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_BASE = PROJECT_ROOT / "config" / "cursors"

_XCURSOR_MAGIC = b"Xcur"
_XCURSOR_HDR = 16
_XC_IMAGE = 0xfffd0002
_XC_SIZE = 0xfffd0004
_XC_VER = 1

CURSOR_SIZES = [24, 48]

THEME_COLORS = {
    "vitre_dark": {
        "body_start": "#0f172a", "body_end": "#1e293b", "border": "#38bdf8",
        "border_width": 1.4, "shadow_alpha": 140,
        "spinner_accent": "#38bdf8", "spinner_tail": "#6366f1",
        "spinner_track_alpha": 45, "accent": "#38bdf8", "core": "#0f172a",
    },
    "vitre_light": {
        "body_start": "#ffffff", "body_end": "#f0f7ff", "border": "#0284c7",
        "border_width": 1.4, "shadow_alpha": 110,
        "spinner_accent": "#0284c7", "spinner_tail": "#38bdf8",
        "spinner_track_alpha": 45, "accent": "#0284c7", "core": "#ffffff",
    },
    "vitre_white_glass": {
        "body_start": "#ffffff", "body_end": "#e2e8f0", "border": "#334155",
        "border_width": 1.2, "shadow_alpha": 100,
        "spinner_accent": "#ffffff", "spinner_tail": "#94a3b8",
        "spinner_track_alpha": 60, "accent": "#64748b", "core": "#ffffff",
    },
    "vitre_black_glass": {
        "body_start": "#0f172a", "body_end": "#1e293b", "border": "#ffffff",
        "border_width": 1.2, "shadow_alpha": 140,
        "spinner_accent": "#ffffff", "spinner_tail": "#94a3b8",
        "spinner_track_alpha": 45, "accent": "#94a3b8", "core": "#1e293b",
    },
}

SHAPES = [
    "left_ptr", "uparrow", "hand2", "xterm",
    "sb_h_double_arrow", "sb_v_double_arrow",
    "split_h", "split_v",
    "nesw-resize", "nwse-resize", "fleur",
    "openhand", "closedhand", "not-allowed", "crosshair",
    "left_ptr_watch",
    "whats_this", "dnd-copy", "dnd-move", "dnd-link",
]

ALIASES = {
    "pointer": "hand2", "default": "left_ptr", "text": "xterm",
    "wait": "left_ptr_watch", "progress": "left_ptr_watch",
    "help": "whats_this", "no-drop": "not-allowed", "move": "fleur",
    "grab": "openhand", "grabbing": "closedhand",
    "size_bdiag": "nwse-resize", "size_fdiag": "nesw-resize",
    "size_hor": "sb_h_double_arrow", "size_ver": "sb_v_double_arrow",
    "col-resize": "split_h", "row-resize": "split_v",
    "h_double_arrow": "split_h", "v_double_arrow": "split_v",
    "vertical-text": "xterm",
}


def _hex(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


def _qc(h, a=255):
    r, g, b = _hex(h)
    from PySide6.QtGui import QColor
    return QColor(r, g, b, a)


def _write_xcursor(filepath, w, h, xhot, yhot, pixels, size):
    img_len = 32 + len(pixels)
    ntoc = 2
    img_off = _XCURSOR_HDR + ntoc * 12
    sz_off = img_off + img_len
    hdr = struct.pack("<4sIIi", _XCURSOR_MAGIC, _XCURSOR_HDR, _XC_VER, ntoc)
    toc = (struct.pack("<III", _XC_IMAGE, 0, img_off)
         + struct.pack("<III", _XC_SIZE, 0, sz_off))
    img = struct.pack("<IIIiiIII", _XC_IMAGE, 0, img_len, w, h, xhot, yhot, 0) + pixels
    sz = struct.pack("<IIIi", _XC_SIZE, 0, 16, size)
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, "wb") as f:
        f.write(hdr + toc + img + sz)


def _render(shape, cols, size):
    from PySide6.QtCore import Qt, QRectF, QPoint
    from PySide6.QtGui import (QPainter, QPixmap, QImage, QColor, QPen, QBrush,
                                QLinearGradient, QConicalGradient, QPainterPath)
    from PySide6.QtWidgets import QApplication
    if QApplication.instance() is None:
        QApplication(sys.argv)

    s = size / 28.0
    canvas = int(size * 2.0)
    cx, cy = canvas / 2.0, canvas / 2.0
    bw = cols.get("border_width", 1.4)
    bs = _qc(cols["body_start"]); be = _qc(cols["body_end"]); bc = _qc(cols["border"])
    sc = _qc("#000000", cols.get("shadow_alpha", 140)); co = _qc(cols.get("core", "#ffffff"))
    ac = _qc(cols["accent"])

    pix = QPixmap(canvas, canvas); pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    hx, hy = 2, 2

    def _sh(path, dx=1.5, dy=2.0):
        sp = QPainterPath(path); sp.translate(dx, dy); p.fillPath(sp, sc)

    def _pen():
        return QPen(bc, max(1.0, bw*s), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)

    def _fill(path):
        _sh(path)
        g = QLinearGradient(0, 0, 18*s, 24*s); g.setColorAt(0.0, bs); g.setColorAt(1.0, be)
        p.setPen(_pen()); p.setBrush(QBrush(g)); p.drawPath(path)

    if shape == "left_ptr":
        pa = QPainterPath()
        pa.moveTo(2*s, 2*s); pa.lineTo(2*s, 24*s); pa.lineTo(7*s, 19*s)
        pa.lineTo(12*s, 27*s); pa.lineTo(15*s, 25*s); pa.lineTo(10.5*s, 17.5*s)
        pa.lineTo(18*s, 17.5*s); pa.closeSubpath(); _fill(pa)
    elif shape == "hand2":
        pa = QPainterPath()
        pa.moveTo(6*s,1*s); pa.lineTo(8.5*s,3.5*s); pa.lineTo(8.5*s,10*s)
        pa.lineTo(12*s,10*s); pa.lineTo(12*s,13*s); pa.lineTo(15*s,13*s)
        pa.lineTo(15*s,16*s); pa.lineTo(18*s,16*s); pa.lineTo(18*s,22.5*s)
        pa.lineTo(6*s,22.5*s); pa.lineTo(2.5*s,17*s); pa.lineTo(2.5*s,13*s)
        pa.lineTo(4.5*s,12*s); pa.lineTo(4.5*s,3.5*s); pa.closeSubpath()
        _fill(pa); hx, hy = int(6*s), int(1*s)
    elif shape == "xterm":
        p.setPen(QPen(sc, 5*s))
        for y in [3*s, 25*s]: p.drawLine(int(8*s), int(y), int(16*s), int(y))
        p.drawLine(int(12*s), int(3*s), int(12*s), int(25*s))
        p.setPen(QPen(bc, 3*s))
        for y in [3*s, 25*s]: p.drawLine(int(8*s), int(y), int(16*s), int(y))
        p.drawLine(int(12*s), int(3*s), int(12*s), int(25*s))
        p.setPen(QPen(co, 1.5*s))
        for y in [3*s, 25*s]: p.drawLine(int(8*s), int(y), int(16*s), int(y))
        p.drawLine(int(12*s), int(3*s), int(12*s), int(25*s))
        hx, hy = int(12*s), int(14*s)
    elif shape in ("sb_h_double_arrow", "sb_v_double_arrow"):
        if shape == "sb_h_double_arrow":
            pa = QPainterPath()
            pa.moveTo(cx-14*s,cy); pa.lineTo(cx-6*s,cy-6*s); pa.lineTo(cx-6*s,cy-2.5*s)
            pa.lineTo(cx+6*s,cy-2.5*s); pa.lineTo(cx+6*s,cy-6*s); pa.lineTo(cx+14*s,cy)
            pa.lineTo(cx+6*s,cy+6*s); pa.lineTo(cx+6*s,cy+2.5*s); pa.lineTo(cx-6*s,cy+2.5*s)
            pa.lineTo(cx-6*s,cy+6*s); pa.closeSubpath()
        else:
            pa = QPainterPath()
            pa.moveTo(cx,cy-14*s); pa.lineTo(cx-6*s,cy-6*s); pa.lineTo(cx-2.5*s,cy-6*s)
            pa.lineTo(cx-2.5*s,cy+6*s); pa.lineTo(cx-6*s,cy+6*s); pa.lineTo(cx,cy+14*s)
            pa.lineTo(cx+6*s,cy+6*s); pa.lineTo(cx+2.5*s,cy+6*s); pa.lineTo(cx+2.5*s,cy-6*s)
            pa.lineTo(cx+6*s,cy-6*s); pa.closeSubpath()
        _sh(pa, 1.0, 1.5); p.setPen(_pen()); p.setBrush(QBrush(bs)); p.drawPath(pa)
        # Arrow heads
        p.setPen(Qt.NoPen); p.setBrush(QBrush(bc))
        if shape == "sb_h_double_arrow":
            p.drawEllipse(QPoint(int(cx-12*s),int(cy)), int(4*s), int(4*s))
            p.drawEllipse(QPoint(int(cx+12*s),int(cy)), int(4*s), int(4*s))
        else:
            p.drawEllipse(QPoint(int(cx),int(cy-12*s)), int(4*s), int(4*s))
            p.drawEllipse(QPoint(int(cx),int(cy+12*s)), int(4*s), int(4*s))
    elif shape in ("split_h", "split_v"):
        if shape == "split_h":
            bar_w = 2.4 * s
            bar_h = 20.0 * s
            bar = QPainterPath()
            bar.addRoundedRect(QRectF(cx - bar_w / 2.0, cy - bar_h / 2.0, bar_w, bar_h), 1.0 * s, 1.0 * s)
            full = QPainterPath(bar)
            for dx in [-1, 1]:
                a = QPainterPath()
                a.moveTo(cx + dx * 13.5 * s, cy)
                a.lineTo(cx + dx * 7.0 * s, cy - 5.5 * s)
                a.lineTo(cx + dx * 7.0 * s, cy - 2.2 * s)
                a.lineTo(cx + dx * 3.2 * s, cy - 2.2 * s)
                a.lineTo(cx + dx * 3.2 * s, cy + 2.2 * s)
                a.lineTo(cx + dx * 7.0 * s, cy + 2.2 * s)
                a.lineTo(cx + dx * 7.0 * s, cy + 5.5 * s)
                a.closeSubpath()
                full.addPath(a)
            _sh(full, 1.2, 1.5)
            g = QLinearGradient(0, cy - 10 * s, 0, cy + 10 * s)
            g.setColorAt(0.0, bs)
            g.setColorAt(1.0, be)
            p.setPen(_pen())
            p.setBrush(QBrush(g))
            p.drawPath(full)
            hx, hy = int(cx), int(cy)
        else:
            bar_w = 20.0 * s
            bar_h = 2.4 * s
            bar = QPainterPath()
            bar.addRoundedRect(QRectF(cx - bar_w / 2.0, cy - bar_h / 2.0, bar_w, bar_h), 1.0 * s, 1.0 * s)
            full = QPainterPath(bar)
            for dy in [-1, 1]:
                a = QPainterPath()
                a.moveTo(cx, cy + dy * 13.5 * s)
                a.lineTo(cx - 5.5 * s, cy + dy * 7.0 * s)
                a.lineTo(cx - 2.2 * s, cy + dy * 7.0 * s)
                a.lineTo(cx - 2.2 * s, cy + dy * 3.2 * s)
                a.lineTo(cx + 2.2 * s, cy + dy * 3.2 * s)
                a.lineTo(cx + 2.2 * s, cy + dy * 7.0 * s)
                a.lineTo(cx + 5.5 * s, cy + dy * 7.0 * s)
                a.closeSubpath()
                full.addPath(a)
            _sh(full, 1.2, 1.5)
            g = QLinearGradient(cx - 10 * s, 0, cx + 10 * s, 0)
            g.setColorAt(0.0, bs)
            g.setColorAt(1.0, be)
            p.setPen(_pen())
            p.setBrush(QBrush(g))
            p.drawPath(full)
            hx, hy = int(cx), int(cy)
    elif shape in ("nesw-resize", "nwse-resize"):
        p.save(); p.translate(cx, cy); p.rotate(45 if shape == "nesw-resize" else -45)
        pa = QPainterPath()
        pa.moveTo(-14*s,0); pa.lineTo(-6*s,-6*s); pa.lineTo(-6*s,-2.5*s)
        pa.lineTo(6*s,-2.5*s); pa.lineTo(6*s,-6*s); pa.lineTo(14*s,0)
        pa.lineTo(6*s,6*s); pa.lineTo(6*s,2.5*s); pa.lineTo(-6*s,2.5*s)
        pa.lineTo(-6*s,6*s); pa.closeSubpath()
        _sh(pa, 1.0, 1.5); p.setPen(_pen()); p.setBrush(QBrush(bs)); p.drawPath(pa)
        # End dots
        p.setPen(Qt.NoPen); p.setBrush(QBrush(bc))
        p.drawEllipse(QPoint(int(-12*s),0), int(3.5*s), int(3.5*s))
        p.drawEllipse(QPoint(int(12*s),0), int(3.5*s), int(3.5*s))
        p.restore()
    elif shape == "fleur":
        al,aw,hl,hw = 12.5*s,3.4*s,5.2*s,9.0*s
        plus = QPainterPath()
        plus.moveTo(cx-aw/2,cy-al+hl); plus.lineTo(cx-aw/2,cy+al-hl)
        plus.lineTo(cx+aw/2,cy+al-hl); plus.lineTo(cx+aw/2,cy-al+hl); plus.closeSubpath()
        hor = QPainterPath()
        hor.moveTo(cx-al+hl,cy-aw/2); hor.lineTo(cx+al-hl,cy-aw/2)
        hor.lineTo(cx+al-hl,cy+aw/2); hor.lineTo(cx-al+hl,cy+aw/2); hor.closeSubpath()
        full = plus.united(hor)
        for dx,dy in [(-1,0),(1,0),(0,-1),(0,1)]:
            t = QPainterPath()
            t.moveTo(cx+dx*al,cy+dy*al)
            t.lineTo(cx+dx*al-dx*hl-(1-abs(dx))*hw/2,cy+dy*al-dy*hl-(1-abs(dy))*hw/2)
            t.lineTo(cx+dx*al-dx*hl+(1-abs(dx))*hw/2,cy+dy*al-dy*hl+(1-abs(dy))*hw/2)
            t.closeSubpath(); full = full.united(t)
        _sh(full, 1.0, 1.5); p.setPen(_pen()); p.setBrush(QBrush(bs)); p.drawPath(full)
        p.setPen(Qt.NoPen); p.setBrush(QBrush(ac))
        p.drawEllipse(int(cx),int(cy),max(2,int(2.2*s)),max(2,int(2.2*s)))
    elif shape == "not-allowed":
        r=10*s; p.setPen(QPen(sc,3.0*s)); p.drawEllipse(int(cx+1),int(cy+1.5),int(r),int(r))
        p.setPen(QPen(QColor("#ef4444"),2.6*s)); p.drawEllipse(int(cx),int(cy),int(r),int(r))
        d=r*0.707; p.drawLine(int(cx-d),int(cy-d),int(cx+d),int(cy+d))
    elif shape == "crosshair":
        p.setPen(QPen(bc,3.0*s))
        for dx in [-1,1]: p.drawLine(int(cx+dx*3*s),int(cy),int(cx+dx*10*s),int(cy))
        for dy in [-1,1]: p.drawLine(int(cx),int(cy+dy*3*s),int(cx),int(cy+dy*10*s))
        p.setPen(QPen(co,1.6*s))
        for dx in [-1,1]: p.drawLine(int(cx+dx*3*s),int(cy),int(cx+dx*10*s),int(cy))
        for dy in [-1,1]: p.drawLine(int(cx),int(cy+dy*3*s),int(cx),int(cy+dy*10*s))
    elif shape == "uparrow":
        pa = QPainterPath()
        pa.moveTo(cx,cy-11*s); pa.lineTo(cx-5*s,cy-5*s); pa.lineTo(cx-2*s,cy-5*s)
        pa.lineTo(cx-2*s,cy+11*s); pa.lineTo(cx+2*s,cy+11*s); pa.lineTo(cx+2*s,cy-5*s)
        pa.lineTo(cx+5*s,cy-5*s); pa.closeSubpath()
        _sh(pa,1.0,1.5); p.setPen(_pen()); p.setBrush(QBrush(bs)); p.drawPath(pa)
        hy = int(cy-11*s)
    elif shape == "left_ptr_watch":
        arrow = QPainterPath()
        arrow.moveTo(2*s,2*s); arrow.lineTo(2*s,22*s); arrow.lineTo(6.5*s,17.5*s)
        arrow.lineTo(10.5*s,25*s); arrow.lineTo(13.5*s,23.5*s); arrow.lineTo(9.5*s,16.5*s)
        arrow.lineTo(16*s,16.5*s); arrow.closeSubpath()
        _sh(arrow,1.5,1.5)
        g = QLinearGradient(0,0,16*s,22*s); g.setColorAt(0.0,bs); g.setColorAt(1.0,be)
        p.setPen(_pen()); p.setBrush(QBrush(g)); p.drawPath(arrow)
        rcx,rcy,rr,rt = 24.0*s,22.0*s,6.5*s,max(2.0,2.4*s)
        tc = _qc("#38bdf8",cols.get("spinner_track_alpha",45))
        p.setBrush(Qt.NoBrush); p.setPen(QPen(tc,rt,Qt.SolidLine,Qt.RoundCap))
        p.drawEllipse(int(rcx),int(rcy),int(rr),int(rr))
        p.save(); p.translate(rcx,rcy)
        sg = QConicalGradient(0,0,0)
        sg.setColorAt(0.0,_qc(cols["spinner_accent"])); sg.setColorAt(0.4,_qc(cols["spinner_tail"]))
        sg.setColorAt(0.75,QColor(0,0,0,0)); sg.setColorAt(1.0,QColor(0,0,0,0))
        p.setPen(QPen(QBrush(sg),rt,Qt.SolidLine,Qt.RoundCap))
        p.drawArc(QRectF(-rr,-rr,rr*2,rr*2),0,int(240*16)); p.restore()
    elif shape == "openhand":
        w_h,h_h=20*s,24*s; x0,y0=cx-w_h/2,cy-h_h/2+1*s
        pa = QPainterPath()
        pa.moveTo(x0+1*s,y0+16*s)
        pa.cubicTo(x0-1*s,y0+13*s,x0-0.5*s,y0+10*s,x0+2*s,y0+9*s)
        pa.lineTo(x0+5*s,y0+11.5*s); pa.lineTo(x0+5.2*s,y0+3.5*s)
        pa.cubicTo(x0+5.2*s,y0+1.2*s,x0+8.2*s,y0+1.2*s,x0+8.2*s,y0+3.8*s)
        pa.lineTo(x0+8.4*s,y0+9.5*s); pa.lineTo(x0+9.6*s,y0+1.0*s)
        pa.cubicTo(x0+9.8*s,y0-1.2*s,x0+12.8*s,y0-1.2*s,x0+12.8*s,y0+1.2*s)
        pa.lineTo(x0+12.6*s,y0+9.5*s); pa.lineTo(x0+13.8*s,y0+2.5*s)
        pa.cubicTo(x0+14.0*s,y0+0.5*s,x0+17.0*s,y0+0.5*s,x0+16.8*s,y0+3.0*s)
        pa.lineTo(x0+16.4*s,y0+10.5*s); pa.lineTo(x0+17.6*s,y0+6.0*s)
        pa.cubicTo(x0+17.8*s,y0+4.2*s,x0+20.4*s,y0+4.5*s,x0+20.0*s,y0+6.8*s)
        pa.lineTo(x0+18.8*s,y0+14*s)
        pa.cubicTo(x0+18.2*s,y0+19*s,x0+15.0*s,y0+22*s,x0+10.0*s,y0+22*s)
        pa.lineTo(x0+4.5*s,y0+21.5*s)
        pa.cubicTo(x0+1.5*s,y0+20.5*s,x0+0.5*s,y0+18.5*s,x0+1*s,y0+16*s)
        pa.closeSubpath()
        _sh(pa,1.5,2.0)
        g=QLinearGradient(x0,y0,x0+w_h,y0+h_h); g.setColorAt(0.0,bs); g.setColorAt(1.0,be)
        p.setPen(_pen()); p.setBrush(QBrush(g)); p.drawPath(pa)
    elif shape == "closedhand":
        w_h,h_h=20*s,21*s; x0,y0=cx-w_h/2,cy-h_h/2+2*s
        pa = QPainterPath()
        pa.moveTo(x0+2*s,y0+18*s)
        pa.cubicTo(x0-0.5*s,y0+15*s,x0-0.5*s,y0+11*s,x0+2.5*s,y0+9.5*s)
        for bx in [3.2,7.0,10.8,14.2]:
            ba=x0+bx*s; bs_=3.6*s
            pa.cubicTo(ba-0.5*s,y0+5.5*s,ba,y0+4.2*s,ba+bs_/2,y0+4.2*s)
            pa.cubicTo(ba+bs_,y0+4.2*s,ba+bs_+0.3*s,y0+5.8*s,ba+bs_-0.2*s,y0+8.0*s)
        pa.lineTo(x0+19*s,y0+10*s)
        pa.cubicTo(x0+20.5*s,y0+12*s,x0+19.5*s,y0+16*s,x0+16.5*s,y0+18.5*s)
        pa.cubicTo(x0+13.5*s,y0+20.5*s,x0+6.0*s,y0+20.5*s,x0+2*s,y0+18*s)
        pa.closeSubpath()
        _sh(pa,1.5,2.0)
        g=QLinearGradient(x0,y0,x0+w_h,y0+h_h); g.setColorAt(0.0,bs); g.setColorAt(1.0,be)
        p.setPen(_pen()); p.setBrush(QBrush(g)); p.drawPath(pa)
    elif shape in ("whats_this","dnd-copy","dnd-move","dnd-link"):
        arrow = QPainterPath()
        arrow.moveTo(2*s,2*s); arrow.lineTo(2*s,24*s); arrow.lineTo(7*s,19*s)
        arrow.lineTo(12*s,27*s); arrow.lineTo(15*s,25*s); arrow.lineTo(10.5*s,17.5*s)
        arrow.lineTo(18*s,17.5*s); arrow.closeSubpath()
        _sh(arrow,1.5,1.5)
        g=QLinearGradient(0,0,18*s,24*s); g.setColorAt(0.0,bs); g.setColorAt(1.0,be)
        p.setPen(_pen()); p.setBrush(QBrush(g)); p.drawPath(arrow)
        bx_,by_=canvas-11*s,canvas-11*s; r=8*s
        p.setPen(QPen(bc,max(1.0,1.2*s))); p.setBrush(QBrush(bs))
        p.drawEllipse(int(bx_),int(by_),int(r),int(r))
        p.setPen(QPen(ac,max(1.4,2.0*s)))
        if shape=="whats_this":
            p.drawText(int(bx_-r),int(by_-r),int(2*r),int(2*r),Qt.AlignCenter,"?")
        elif shape=="dnd-copy":
            p.drawLine(int(bx_-3.5*s),int(by_),int(bx_+3.5*s),int(by_))
            p.drawLine(int(bx_),int(by_-3.5*s),int(bx_),int(by_+3.5*s))
        elif shape=="dnd-move":
            p.drawLine(int(bx_-4*s),int(by_),int(bx_+4*s),int(by_))
            p.drawLine(int(bx_),int(by_-4*s),int(bx_),int(by_+4*s))
        elif shape=="dnd-link":
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QRectF(bx_-4.5*s,by_-2.5*s,5*s,5*s))
            p.drawEllipse(QRectF(bx_-0.5*s,by_-2.5*s,5*s,5*s))

    p.end()
    img = pix.toImage().convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    ptr = img.bits()
    if ptr is None:
        return b"", 0, 0, hx, hy
    return bytes(ptr), img.width(), img.height(), hx, hy


def gen_theme(name, colors, size):
    theme_dir = OUTPUT_BASE / name / "cursors"
    theme_dir.mkdir(parents=True, exist_ok=True)
    count = 0
    for shape in SHAPES:
        pixels, w, h, hx, hy = _render(shape, colors, size)
        if not pixels or w == 0:
            continue
        _write_xcursor(theme_dir / shape, w, h, hx, hy, pixels, size)
        count += 1
    for alias, target in ALIASES.items():
        ap = theme_dir / alias; tp = theme_dir / target
        if tp.exists():
            try:
                import shutil
                shutil.copy2(tp, ap)
            except Exception:
                pass
    idx = OUTPUT_BASE / name / "index.theme"
    idx.write_text(
        f"[Icon Theme]\nName={name}\nComment=Artan OS {name}\n"
        f"Inherits=Adwaita\nDirectories=cursors\n\n[cursors]\n"
        f"Size={size}\nType=Scalable\nMinSize=16\nMaxSize=64\n",
        encoding="utf-8"
    )
    return count


if __name__ == "__main__":
    print("XCursor tema üretiliyor...")
    total = 0
    for base_name, colors in THEME_COLORS.items():
        for size in CURSOR_SIZES:
            theme_name = f"{base_name}_{size}"
            n = gen_theme(theme_name, colors, size)
            print(f"  {theme_name}: {n} dosya")
            total += n
            if base_name == "vitre_light":
                aero_name = f"vitre_light_aero_{size}"
                n_aero = gen_theme(aero_name, colors, size)
                print(f"  {aero_name}: {n_aero} dosya")
                total += n_aero
    print(f"Tamamlandı! Toplam: {total} dosya")
