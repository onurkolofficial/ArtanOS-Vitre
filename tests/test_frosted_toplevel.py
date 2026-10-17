#!/usr/bin/env python3
"""
Frosted glass on top-level application windows
(src/vitre_shell/qvitre/frosted.py).

An app that runs as its own process cannot ask the compositor where it is, and
nobody tells it when it gains focus. These tests cover the three things the
mixin has to get right on its own as a result: the backdrop follows the real
screen position, the accent border follows focus, and a frame is reserved for
the drop shadow.
"""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt, QEvent  # noqa: E402
from PySide6.QtGui import QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication, QMainWindow, QWidget  # noqa: E402
from src.vitre_shell.core.config import config  # noqa: E402
from src.vitre_shell.qvitre.frosted import FrostedGlassMixin  # noqa: E402

_app = QApplication.instance() or QApplication([])


class _Central(QWidget):
    def __init__(self):
        super().__init__()
        self.setStyleSheet("background: transparent;")


class FrostedWindow(FrostedGlassMixin, QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setCentralWidget(_Central())
        self.resize(420, 320)
        self.init_frosted_glass()


def _central(win):
    return win.centralWidget()


class TestFrostedBackdropPosition(unittest.TestCase):

    def setUp(self):
        self.win = FrostedWindow()
        self.win.show()

    def tearDown(self):
        self.win.close()

    def test_position_comes_from_the_compositor(self):
        with patch("src.vitre_shell.core.window_move.position",
                   return_value=(310, 120)):
            self.assertEqual(self.win._frosted_global_pos(), QPoint(310, 120))

    def test_qt_position_is_only_a_fallback(self):
        """Without a launch token there is no way to ask arvit; Qt's own
        global position is then the best available answer."""
        with patch("src.vitre_shell.core.window_move.position",
                   return_value=None), \
             patch("src.vitre_shell.core.window_move.position_offset",
                   return_value=(0, 0)):
            expected = self.win.mapToGlobal(QPoint(0, 0))
            self.assertEqual(self.win._frosted_global_pos(), expected)

    def test_move_repaints_the_whole_window(self):
        """A partial repaint after a move would leave freshly drawn pixels
        sampling the wallpaper at the new position next to stale ones drawn
        at the old one — the blur would look torn in half."""
        seen = []
        with patch.object(self.win, "_frosted_repaint",
                          side_effect=lambda full=False: seen.append(full)):
            self.win._frosted_set_backdrop_pos((50, 60))
        self.assertEqual(seen, [True])

    def test_same_position_does_not_repaint(self):
        self.win._frosted_set_backdrop_pos((50, 60))
        seen = []
        with patch.object(self.win, "_frosted_repaint",
                          side_effect=lambda full=False: seen.append(full)):
            self.win._frosted_set_backdrop_pos((50, 60))
        self.assertEqual(seen, [])

    def test_paint_reads_the_cached_origin(self):
        """paintEvent runs on every partial repaint; asking the compositor
        there would make dragging stutter."""
        self.win._frosted_set_backdrop_pos((70, 80))
        self.assertEqual(self.win._frosted_backdrop_origin(), QPoint(70, 80))


class TestFrostedFocusBorder(unittest.TestCase):

    def setUp(self):
        self.win = FrostedWindow()
        self.win.show()

    def tearDown(self):
        self.win.close()

    def test_focused_window_gets_the_accent_border(self):
        self.win.set_frosted_active(True)
        _tint, border, width, _radius = self.win._frosted_palette()
        self.assertEqual(width, 2.0)
        self.assertEqual(border.red(), 56)  # #38bdf8

    def test_unfocused_window_gets_a_thin_neutral_border(self):
        self.win.set_frosted_active(True)
        self.win.set_frosted_active(False)
        _tint, border, width, _radius = self.win._frosted_palette()
        self.assertEqual(width, 1.0)
        self.assertNotEqual((border.red(), border.green(), border.blue()),
                            (56, 189, 248))

    def test_activation_change_updates_the_border(self):
        """There is no window manager to broadcast focus: the compositor's
        activate event arrives here as Qt's ActivationChange."""
        self.win.set_frosted_active(True)
        with patch.object(type(self.win), "isActiveWindow", return_value=False):
            self.win.changeEvent(QEvent(QEvent.Type.ActivationChange))
        self.assertFalse(self.win._frosted_active)

    def test_shadow_follows_focus(self):
        self.win.set_frosted_active(True)
        active = self.win._frosted_shadow_params()
        self.win.set_frosted_active(False)
        inactive = self.win._frosted_shadow_params()
        self.assertGreater(active[1], inactive[1])  # wider when focused
        self.assertGreater(active[2], inactive[2])  # and pushed further down


class TestFrostedFraming(unittest.TestCase):

    def setUp(self):
        self.win = FrostedWindow()
        self.win.show()

    def tearDown(self):
        self.win.close()

    def test_a_frame_is_reserved_for_the_shadow(self):
        self.assertEqual(self.win.contentsMargins().left(),
                         self.win._frosted_margin())
        self.assertEqual(_central(self.win).x(), self.win._frosted_margin())

    def test_shadows_off_means_no_frame(self):
        self.win.set_shadows(False)
        self.assertEqual(self.win._frosted_margin(), 0)
        self.assertEqual(self.win.contentsMargins().left(), 0)

    def test_maximized_window_drops_the_frame(self):
        self.win.set_shadows(True)
        self.win.showMaximized()
        self.win._frosted_apply_margin()
        self.assertEqual(self.win._frosted_margin(), 0)


class TestFrostedPainting(unittest.TestCase):

    def setUp(self):
        self.win = FrostedWindow()
        self.win._frosted_set_backdrop_pos((0, 0))
        self.win.show()

    def tearDown(self):
        self.win.close()

    def test_paint_does_not_raise(self):
        from src.vitre_shell.core import blur as blur_mod
        with patch.object(blur_mod.SharedBlurProvider, "get_slice",
                          return_value=None):
            target = QPixmap(self.win.size())
            self.win.render(target)
        self.assertFalse(target.isNull())

    def test_blur_can_be_switched_off(self):
        old = config.get("theme.blurEnabled", True)
        try:
            config.set("theme.blurEnabled", False, auto_save=False)
            from src.vitre_shell.core import blur as blur_mod
            with patch.object(blur_mod.SharedBlurProvider, "get_slice") as sliced:
                target = QPixmap(self.win.size())
                self.win.render(target)
            # Disabled blur paints a solid tint instead of sampling the
            # wallpaper: the shared cache must not be touched at all.
            sliced.assert_not_called()
        finally:
            config.set("theme.blurEnabled", old, auto_save=False)

    def test_compositor_blur_bypasses_wallpaper_slice(self):
        """When hardware compositor blur is active, the window must not sample
        wallpaper slices on the CPU, ensuring 0 drag latency and 0 refresh jitter."""
        from src.vitre_shell.core import blur as blur_mod
        self.win._compositor_blur_active = True
        try:
            with patch.object(blur_mod.SharedBlurProvider, "get_slice") as sliced:
                target = QPixmap(self.win.size())
                self.win.render(target)
            sliced.assert_not_called()
            self.assertFalse(target.isNull())
        finally:
            self.win._compositor_blur_active = False

    def test_compositor_blur_socket_helpers(self):
        """Verify window_move helper commands format correct control strings."""
        from src.vitre_shell.core import window_move
        with patch.object(window_move, "_send", return_value="OK") as mock_send:
            ok = window_move.set_compositor_blur(True, token_or_id="tok123")
            self.assertTrue(ok)
            mock_send.assert_called_with("BLUR:tok123:1\n")

            ok_off = window_move.set_compositor_blur(False, token_or_id="tok123")
            self.assertTrue(ok_off)
            mock_send.assert_called_with("BLUR:tok123:0\n")

            ok_all = window_move.set_global_blur(True)
            self.assertTrue(ok_all)

class TestFrostedWindowManagement(unittest.TestCase):

    def setUp(self):
        self.win = FrostedWindow()
        self.win.resize(800, 600)
        self.win.show()

    def tearDown(self):
        self.win.close()

    def test_resize_edge_detection(self):
        # Window size is 800x600, margin is 8, grip is max(8, 8+4) = 12
        self.assertEqual(self.win._get_resize_edge(QPoint(5, 300)), 4)  # Left
        self.assertEqual(self.win._get_resize_edge(QPoint(795, 300)), 8)  # Right
        self.assertEqual(self.win._get_resize_edge(QPoint(400, 5)), 1)  # Top
        self.assertEqual(self.win._get_resize_edge(QPoint(400, 595)), 2)  # Bottom
        self.assertEqual(self.win._get_resize_edge(QPoint(5, 5)), 5)  # Top-Left (1 | 4)
        self.assertEqual(self.win._get_resize_edge(QPoint(795, 5)), 9)  # Top-Right (1 | 8)
        self.assertEqual(self.win._get_resize_edge(QPoint(400, 300)), 0)  # Center (no resize)

    def test_resize_socket_helper(self):
        from src.vitre_shell.core import window_move
        with patch.object(window_move, "token", return_value="tok456"), \
             patch.object(window_move, "_send", return_value="OK") as mock_send:
            ok = window_move.begin_resize(1 | 8)
            self.assertTrue(ok)
            mock_send.assert_called_with("BEGINRESIZE:tok456:9\n")

    def test_toggle_maximize(self):
        with patch.object(self.win, "showMaximized") as mock_max, \
             patch.object(self.win, "showNormal") as mock_norm:
            self.win._is_maximized = False
            self.win._toggle_maximize()
            mock_max.assert_called_once()
            self.assertTrue(self.win._is_maximized)

            self.win._toggle_maximize()
            mock_norm.assert_called_once()
            self.assertFalse(self.win._is_maximized)

    def test_install_titlebar_drag_hooks(self):
        from src.vitre_shell.core.window_move import install_titlebar_drag
        tb = QWidget(self.win)
        ctrl = install_titlebar_drag(tb)
        self.assertIsNotNone(ctrl)
        self.assertTrue(hasattr(tb, "handle_titlebar_context_menu"))
        self.assertTrue(callable(tb.handle_titlebar_context_menu))


if __name__ == "__main__":
    unittest.main()