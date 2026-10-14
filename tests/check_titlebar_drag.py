"""Checks the title-bar drag, including backdrop tracking *during* the drag.

Background: arvit keeps the pointer grab to itself while moving a window and
deliberately stops forwarding motion to the client, so the app cannot learn
its new position from Qt events. The frosted backdrop would then stay frozen
while the window slides underneath it. This asserts the controller polls the
compositor and repaints when the position changes.
"""
import os
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402
from PySide6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QMouseEvent  # noqa: E402

app = QApplication(sys.argv)

from src.vitre_shell.core import window_move  # noqa: E402

failures = []


def check(label, cond):
    print(f"  {label:<54} {'OK' if cond else 'BASARISIZ'}")
    if not cond:
        failures.append(label)


class FakeTitleBar(QWidget):
    """Mimics TerminalTitleBar: own handlers plus a forwarding entry point."""

    def __init__(self):
        super().__init__()
        self.calls = []
        self.repaint_calls = 0
        self._parent = QWidget()

    def window(self):
        return self._parent

    def mousePressEvent(self, e):
        self.calls.append("press")

    def mouseReleaseEvent(self, e):
        self.calls.append("release")

    def handle_titlebar_mouse_press(self, e):
        self.mousePressEvent(e)

    def handle_titlebar_mouse_release(self, e):
        self.mouseReleaseEvent(e)


def ev(widget, kind, button):
    return QMouseEvent(kind, QPointF(10, 10), QPointF(10, 10), button,
                       button if kind == QEvent.Type.MouseButtonPress
                       else Qt.MouseButton.NoButton,
                       Qt.KeyboardModifier.NoModifier)


PRESS = QEvent.Type.MouseButtonPress
RELEASE = QEvent.Type.MouseButtonRelease

print("a) dogrudan basma (Qt event dispatch)")
bar = FakeTitleBar()
with patch.object(window_move, "begin_move", return_value=True):
    ctl = window_move.install_titlebar_drag(bar)
    bar.mousePressEvent(ev(bar, PRESS, Qt.MouseButton.LeftButton))
    check("basma compositor'a iletildi", ctl.dragging)
    check("kendi handler'i cagrilmadi", bar.calls == [])
    bar.mouseReleaseEvent(ev(bar, RELEASE, Qt.MouseButton.LeftButton))
    check("birtakimde durduruldu", not ctl.dragging)

print("b) tab bar yolu (dogrudan cagri -> event filter'i atlar)")
bar2 = FakeTitleBar()
with patch.object(window_move, "begin_move", return_value=True):
    ctl2 = window_move.install_titlebar_drag(bar2)
    bar2.handle_titlebar_mouse_press(ev(bar2, PRESS, Qt.MouseButton.LeftButton))
    check("basma compositor'a iletildi", ctl2.dragging)
    bar2.handle_titlebar_mouse_release(ev(bar2, RELEASE, Qt.MouseButton.LeftButton))
    check("birtakimde durduruldu", not ctl2.dragging)

print("c) token yoksa mevcut davranis korunur")
bar3 = FakeTitleBar()
with patch.object(window_move, "begin_move", return_value=False):
    ctl3 = window_move.install_titlebar_drag(bar3)
    bar3.mousePressEvent(ev(bar3, PRESS, Qt.MouseButton.LeftButton))
    check("ozgemi handler'a dusuldu", bar3.calls == ["press"])
    bar3.handle_titlebar_mouse_press(ev(bar3, PRESS, Qt.MouseButton.LeftButton))
    check("yonlendirme de handler'a dusuldu",
          bar3.calls == ["press", "press"])
    check("zamanlayici baslamadi", ctl3._timer is None)

print("d) arka plan sürükleme sırasinda takip ediyor")
bar4 = FakeTitleBar()
with patch.object(window_move, "begin_move", return_value=True):
    with patch.object(window_move, "position", return_value=(100, 100)):
        ctl4 = window_move.install_titlebar_drag(bar4)
        bar4.mousePressEvent(ev(bar4, PRESS, Qt.MouseButton.LeftButton))

        repaints = []
        bar4._parent.update = lambda: repaints.append(1)

        # Konum degismedi -> yeniden boyama yok
        ctl4._poll()
        check("konum degismediginde boyama yok", repaints == [])

        # Konum degisti -> arka plan yeniden boyanir
        with patch.object(window_move, "position", return_value=(340, 210)):
            ctl4._poll()
        check("konum degisince boyama tetiklendi", len(repaints) == 1)
        check("offset guncellendi",
              window_move.position_offset() == (340, 210))

        # Ikinci konum degisimi de boyar
        with patch.object(window_move, "position", return_value=(500, 400)):
            ctl4._poll()
        check("her konum degisimi boyar", len(repaints) == 2)
        check("son offset", window_move.position_offset() == (500, 400))

        bar4.mouseReleaseEvent(ev(bar4, RELEASE, Qt.MouseButton.LeftButton))
        check("birtakimde zamanlayici durdu",
              ctl4._timer is not None and not ctl4._timer.isActive())

print()
print("SONUC:", "TUMU GECTI" if not failures else f"HATALI: {failures}")
sys.exit(1 if failures else 0)