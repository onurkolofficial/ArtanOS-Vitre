"""
QArtan Linux Drag Scroll — mobil benzeri fare sürükleme ile kaydırma

QScrollArea.viewport() üzerinde ve tüm boş alanlarda sol tuş basılı tutularak
aşağı-yukarı ve sağa-sola sürükleme sağlar.
Etkileşimli buton, girdi ve kaydırıcı bileşenlerini korur.
"""

from typing import Optional, Set
from PySide6.QtCore import QObject, QPoint, QEvent, Qt
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QScrollArea, QScroller, QScrollerProperties, QWidget,
    QPushButton, QToolButton, QRadioButton, QCheckBox, QCommandLinkButton,
    QLineEdit, QTextEdit, QPlainTextEdit, QTextBrowser,
    QScrollBar, QSlider, QDial, QAbstractSlider, QAbstractSpinBox,
    QComboBox, QFontComboBox, QTabBar, QHeaderView, QMenu, QMenuBar,
    QAbstractItemView
)

INTERACTIVE_WIDGET_TYPES = (
    QPushButton, QToolButton, QRadioButton, QCheckBox, QCommandLinkButton,
    QLineEdit, QTextEdit, QPlainTextEdit, QTextBrowser,
    QScrollBar, QSlider, QDial, QAbstractSlider, QAbstractSpinBox,
    QComboBox, QFontComboBox, QTabBar, QHeaderView, QMenu, QMenuBar,
)


class DragScrollFilter(QObject):
    """Manuel drag-scroll filtresi: boş alanlarda sol tuş ile dikey ve yatay kaydırma.

    Viewport ve tüm descendant'larında çalışır, içerik dinamik yenilense bile
    bağlantıyı korur ve etkileşimli kontrollerin tıklanmasını engellemez.
    """

    def __init__(self, scroll_area: QScrollArea):
        super().__init__(scroll_area)
        self._area = scroll_area
        self._pressed = False
        self._dragging = False
        self._start_global = QPoint()
        self._start_v = 0
        self._start_h = 0
        self._installed_objects: Set[int] = set()
        self._install_on_viewport_tree()

    def _install_on_viewport_tree(self):
        """Viewport ve içerik widget ağacına event filtresini yerleştirir."""
        try:
            vp = self._area.viewport()
        except RuntimeError:
            return

        if vp and id(vp) not in self._installed_objects:
            try:
                vp.installEventFilter(self)
                self._installed_objects.add(id(vp))
            except Exception:
                pass

            for child in vp.findChildren(QObject):
                if id(child) not in self._installed_objects:
                    try:
                        child.installEventFilter(self)
                        self._installed_objects.add(id(child))
                    except Exception:
                        pass

        try:
            w = self._area.widget()
        except RuntimeError:
            w = None

        if w and id(w) not in self._installed_objects:
            try:
                w.installEventFilter(self)
                self._installed_objects.add(id(w))
            except Exception:
                pass

            for child in w.findChildren(QObject):
                if id(child) not in self._installed_objects:
                    try:
                        child.installEventFilter(self)
                        self._installed_objects.add(id(child))
                    except Exception:
                        pass

    def _is_interactive_widget(self, obj) -> bool:
        """Etkileşimli bir kontrol (buton, input, slider vs.) olup olmadığını belirler."""
        if obj is None:
            return False

        # Nesnenin kendisi kontrol türü mü?
        if isinstance(obj, INTERACTIVE_WIDGET_TYPES):
            return True

        if hasattr(obj, "no_drag_scroll") and getattr(obj, "no_drag_scroll", False):
            return True

        if hasattr(obj, "app"):  # Launcher app card / icon drag
            return True

        try:
            if obj.property("no_drag_scroll") is True:
                return True
        except Exception:
            pass

        # Üst öğelerden birisi etkileşimli bir buton/input ise yine koru
        try:
            vp = self._area.viewport()
        except RuntimeError:
            vp = None

        try:
            cur = obj.parent() if hasattr(obj, "parent") else None
            while cur is not None and cur is not vp and cur is not self._area:
                if isinstance(cur, INTERACTIVE_WIDGET_TYPES):
                    return True
                if hasattr(cur, "no_drag_scroll") and getattr(cur, "no_drag_scroll", False):
                    return True
                if hasattr(cur, "app"):
                    return True
                try:
                    if cur.property("no_drag_scroll") is True:
                        return True
                except Exception:
                    pass
                cur = cur.parent() if hasattr(cur, "parent") else None
        except Exception:
            pass

        return False

    def _is_in_viewport_tree(self, obj) -> bool:
        if obj is None:
            return False

        # Etkileşimli kontrolleri ele geçirme
        if self._is_interactive_widget(obj):
            return False

        try:
            vp = self._area.viewport()
        except RuntimeError:
            return False

        if obj is vp:
            return True

        try:
            w = self._area.widget()
        except RuntimeError:
            w = None

        if obj is w:
            return True

        try:
            if vp and isinstance(obj, QWidget) and vp.isAncestorOf(obj):
                return True
        except RuntimeError:
            pass

        try:
            if w and isinstance(obj, QWidget) and w.isAncestorOf(obj):
                return True
        except RuntimeError:
            pass

        try:
            if obj is self._area:
                return True
        except RuntimeError:
            pass

        return False

    def _is_near_window_edge(self, global_pos: QPoint) -> bool:
        """Pencere yeniden boyutlandırma kenarlarına yakın olup olmadığını kontrol eder."""
        try:
            cur = self._area
            while cur is not None:
                if hasattr(cur, "_get_resize_edge"):
                    ws = getattr(cur, "window_state", None)
                    ws_val = getattr(ws, "value", ws)
                    if ws_val != "maximized":
                        lp = cur.mapFromGlobal(global_pos)
                        if cur._get_resize_edge(lp) != 0:
                            return True
                    break
                cur = cur.parentWidget()
        except Exception:
            pass
        return False

    def eventFilter(self, obj, event):
        try:
            et = event.type()

            # Dinamik olarak eklenen yeni nesnelere filtreyi otomatik bağla
            if et == QEvent.Type.ChildAdded:
                child = event.child()
                if child and id(child) not in self._installed_objects:
                    try:
                        child.installEventFilter(self)
                        self._installed_objects.add(id(child))
                    except Exception:
                        pass

            if not self._is_in_viewport_tree(obj):
                return False

            # Do not intercept drag scroll on interactive controls or draggable cards
            if isinstance(obj, INTERACTIVE_WIDGET_TYPES) or hasattr(obj, "_start_drag") or hasattr(obj, "_drag_start_pos"):
                return False
            cur_p = getattr(obj, "parentWidget", lambda: None)()
            while cur_p is not None and cur_p is not self._area:
                if isinstance(cur_p, INTERACTIVE_WIDGET_TYPES) or hasattr(cur_p, "_start_drag"):
                    return False
                cur_p = getattr(cur_p, "parentWidget", lambda: None)()

            if et == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                if self._is_near_window_edge(gp):
                    return False

                self._pressed = True
                self._dragging = False
                self._start_global = gp
                self._start_v = self._area.verticalScrollBar().value()
                self._start_h = self._area.horizontalScrollBar().value()
                return False

            if et == QEvent.Type.MouseMove and self._pressed and (event.buttons() & Qt.MouseButton.LeftButton):
                gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                if not self._dragging and self._is_near_window_edge(gp):
                    return False

                delta = gp - self._start_global
                if not self._dragging and delta.manhattanLength() > 6:
                    self._dragging = True
                    try:
                        from src.vitre_shell.services.cursor_service import cursor_service
                        self._area.viewport().setCursor(cursor_service.cursor(Qt.CursorShape.ClosedHandCursor))
                    except Exception:
                        try:
                            self._area.viewport().setCursor(QCursor(Qt.CursorShape.ClosedHandCursor))
                        except Exception:
                            pass

                if self._dragging:
                    try:
                        if self._area.verticalScrollBarPolicy() != Qt.ScrollBarPolicy.ScrollBarAlwaysOff:
                            self._area.verticalScrollBar().setValue(self._start_v - delta.y())
                        if self._area.horizontalScrollBarPolicy() != Qt.ScrollBarPolicy.ScrollBarAlwaysOff:
                            self._area.horizontalScrollBar().setValue(self._start_h - delta.x())
                    except RuntimeError:
                        pass
                    return True

            if et in (QEvent.Type.Leave, QEvent.Type.FocusOut) and self._dragging:
                self._pressed = False
                self._dragging = False
                try:
                    self._area.viewport().unsetCursor()
                except Exception:
                    pass

            if et == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton:
                was_dragging = self._dragging
                self._pressed = False
                self._dragging = False
                try:
                    self._area.viewport().unsetCursor()
                except RuntimeError:
                    pass

                if was_dragging:
                    return True

                # Tam ekran Launcher'da boş alana tıklandığında kapatma kontrolü
                gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                delta_len = (gp - self._start_global).manhattanLength()
                if delta_len < 6:
                    cur = self._area.parentWidget()
                    while cur is not None:
                        if hasattr(cur, "_fullscreen") and hasattr(cur, "_is_empty_space_click") and getattr(cur, "_fullscreen", False):
                            if cur._is_empty_space_click(gp):
                                cur.animate_close()
                                return True
                            break
                        cur = cur.parentWidget()

                return False

        except RuntimeError:
            return False
        except Exception:
            return False

        return False


def enable_drag_scroll(scroll_area: QScrollArea, use_qscroller: bool = False) -> None:
    """
    QScrollArea için mobil benzeri boş alan fare sürükle-kaydır özelliğini etkinleştirir.

    - Hem dikey hem yatay 2 boyutlu eksende kaydırır
    - Etkileşimli buton ve alanları korur
    - Yenilenen içeriklerde dinamik olarak çalışır
    """
    if not isinstance(scroll_area, QScrollArea):
        return

    viewport = scroll_area.viewport()
    if viewport is None:
        return

    already = getattr(scroll_area, "_drag_scroll_enabled", False)
    if not already:
        scroll_area._drag_scroll_enabled = True
        if use_qscroller:
            try:
                QScroller.grabGesture(viewport, QScroller.ScrollerGestureType.TouchGesture)
                scroller = QScroller.scroller(viewport)
                props = scroller.scrollerProperties()
                try:
                    props.setScrollMetric(QScrollerProperties.ScrollMetric.VerticalOvershootPolicy, QScrollerProperties.OvershootPolicy.OvershootAlwaysOff)
                    props.setScrollMetric(QScrollerProperties.ScrollMetric.HorizontalOvershootPolicy, QScrollerProperties.OvershootPolicy.OvershootAlwaysOff)
                except Exception:
                    pass
                scroller.setScrollerProperties(props)
            except Exception:
                pass
        try:
            viewport.setMouseTracking(True)
        except Exception:
            pass
    else:
        existing = getattr(scroll_area, "_drag_filter", None)
        if existing and hasattr(existing, "_install_on_viewport_tree"):
            try:
                existing._install_on_viewport_tree()
            except Exception:
                pass
            return

    try:
        flt = DragScrollFilter(scroll_area)
        scroll_area._drag_filter = flt
        if not hasattr(scroll_area, "_drag_filters"):
            scroll_area._drag_filters = []
        scroll_area._drag_filters.append(flt)
    except Exception:
        pass


def enable_window_drag_scroll(widget: QWidget, recursive: bool = True) -> None:
    """
    Belirtilen pencere veya bileşen ağacındaki tüm QScrollArea alanlarına
    otomatik olarak drag-scroll özelliğini bağlar.
    """
    if not widget:
        return

    if isinstance(widget, QScrollArea):
        enable_drag_scroll(widget)

    if recursive:
        try:
            for sa in widget.findChildren(QScrollArea):
                try:
                    enable_drag_scroll(sa)
                except Exception:
                    pass
        except Exception:
            pass


__all__ = ["DragScrollFilter", "enable_drag_scroll", "enable_window_drag_scroll"]
