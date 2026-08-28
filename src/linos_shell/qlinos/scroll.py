"""
QLinOS Drag Scroll — mobil benzeri fare sürükleme ile kaydırma

QScrollArea.viewport() üzerinde sol tuş basılı tutularak
aşağı-yukarı ve sağa-sola sürükleme sağlar.
QScroller kullanır, yoksa manuel fallback ile çalışır.
"""

from PySide6.QtCore import QObject, QPoint, QEvent, Qt, QTimer
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QScrollArea, QScroller, QScrollerProperties, QWidget,
    QPushButton, QToolButton, QLineEdit,
)


class DragScrollFilter(QObject):
    """Manuel fallback: viewport üzerinde sol tuş drag ile kaydırma.

    Viewport ve tüm descendant'larında çalışır, içerik yenilense bile
    viewport üzerinden gelen event'ler de handle edilir.
    """

    def __init__(self, scroll_area: QScrollArea):
        super().__init__(scroll_area)
        self._area = scroll_area
        self._pressed = False
        self._dragging = False
        self._start_global = QPoint()
        self._start_v = 0
        self._start_h = 0
        self._install_on_viewport_tree()

    def _install_on_viewport_tree(self):
        vp = self._area.viewport()
        if vp:
            vp.installEventFilter(self)
            # Viewport içindeki tüm mevcut child'lara da kur
            for child in vp.findChildren(QObject):
                try:
                    child.installEventFilter(self)
                except Exception:
                    pass
        w = self._area.widget()
        if w:
            w.installEventFilter(self)
            for child in w.findChildren(QObject):
                try:
                    child.installEventFilter(self)
                except Exception:
                    pass

    def _is_in_viewport_tree(self, obj) -> bool:
        if obj is None:
            return False
        # Do not intercept app items or interactive buttons so they can drag & click
        if hasattr(obj, "app") or isinstance(obj, (QPushButton, QToolButton, QLineEdit)):
            return False
        try:
            vp = self._area.viewport()
        except RuntimeError:
            return False
        if obj is vp:
            return True
        try:
            if vp and isinstance(obj, QWidget) and vp.isAncestorOf(obj):
                # If this child or any of its ancestors is an app item, ignore
                cur = obj
                while cur is not None and cur is not vp:
                    if hasattr(cur, "app") or isinstance(cur, (QPushButton, QToolButton, QLineEdit)):
                        return False
                    cur = cur.parent() if hasattr(cur, "parent") else None
                return True
        except RuntimeError:
            pass
        try:
            w = self._area.widget()
        except RuntimeError:
            w = None
        if obj is w:
            return True
        try:
            if w and isinstance(obj, QWidget) and w.isAncestorOf(obj):
                cur = obj
                while cur is not None and cur is not w:
                    if hasattr(cur, "app") or isinstance(cur, (QPushButton, QToolButton, QLineEdit)):
                        return False
                    cur = cur.parent() if hasattr(cur, "parent") else None
                return True
        except RuntimeError:
            pass
        try:
            if obj is self._area:
                return True
        except RuntimeError:
            pass
        return False

    def eventFilter(self, obj, event):
        try:
            if not self._is_in_viewport_tree(obj):
                return False
        except RuntimeError:
            return False

        try:
            et = event.type()
            if et == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
                self._pressed = True
                self._dragging = False
                gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                self._start_global = gp
                self._start_v = self._area.verticalScrollBar().value()
                self._start_h = self._area.horizontalScrollBar().value()
                return False

            if et == QEvent.MouseMove and self._pressed:
                gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                delta = gp - self._start_global
                if not self._dragging and delta.manhattanLength() > 6:
                    self._dragging = True
                    try:
                        self._area.viewport().setCursor(QCursor(Qt.ClosedHandCursor))
                    except RuntimeError:
                        pass
                if self._dragging:
                    try:
                        self._area.verticalScrollBar().setValue(self._start_v - delta.y())
                        self._area.horizontalScrollBar().setValue(self._start_h - delta.x())
                    except RuntimeError:
                        pass
                    return True

            if et == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
                was_dragging = self._dragging
                self._pressed = False
                if self._dragging:
                    self._dragging = False
                    try:
                        self._area.viewport().unsetCursor()
                    except RuntimeError:
                        pass
                    return True
                self._dragging = False
                try:
                    self._area.viewport().unsetCursor()
                except RuntimeError:
                    pass

                # If inside Fullscreen Launcher and user clicked on empty scroll space without dragging:
                gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                delta_len = (gp - self._start_global).manhattanLength()
                if not was_dragging and delta_len < 6:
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
            # ScrollArea zaten silinmiş
            return False
        except Exception:
            return False

        return False


def enable_drag_scroll(scroll_area: QScrollArea, use_qscroller: bool = True) -> None:
    """
    QScrollArea için mobil benzeri sürükle-kaydır özelliğini etkinleştir.

    - Önce QScroller ile dener (kinetic, en iyi deneyim)
    - Başarısız olursa manuel DragScrollFilter fallback kullanır
    - Dikey + yatay her iki eksende çalışır
    - İçerik yenilense bile (launcher rebuild) tekrar çağrılabilir
    """
    if not isinstance(scroll_area, QScrollArea):
        return

    viewport = scroll_area.viewport()
    if viewport is None:
        return

    already = getattr(scroll_area, "_drag_scroll_enabled", False)
    if not already:
        scroll_area._drag_scroll_enabled = True
        # QScroller — sadece dokunmatik için (TouchGesture), fare için manuel DragScrollFilter daha güvenilir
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
                try:
                    props.setScrollMetric(QScrollerProperties.ScrollMetric.FrameRate, QScrollerProperties.Fps60)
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
        # Zaten etkin — içerik yenilenmiş olabilir, filtreyi tazele
        # Mevcut filtre viewport ağacını yeniden tara
        existing = getattr(scroll_area, "_drag_filter", None)
        if existing and hasattr(existing, "_install_on_viewport_tree"):
            try:
                existing._install_on_viewport_tree()
            except Exception:
                pass
            return

    # Manuel fallback — ilk kurulumda veya filtre yoksa ekle
    try:
        flt = DragScrollFilter(scroll_area)
        scroll_area._drag_filter = flt
        if not hasattr(scroll_area, "_drag_filters"):
            scroll_area._drag_filters = []
        scroll_area._drag_filters.append(flt)
    except Exception:
        pass
