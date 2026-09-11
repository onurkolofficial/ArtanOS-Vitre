import sys
import unittest
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtCore import QSize
from src.vitre_locales import set_language, _
from src.vitre_shell.window_manager.manager import VitreWindowManager
from src.vitre_settings.window import create_settings_widget, SettingsContentWidget

class DummyDesktop(QWidget):
    def __init__(self):
        super().__init__()
        self.theme = None
        self.active_workspace = 0

class TestSidebarAndTitle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def test_sidebar_and_dynamic_title(self):
        set_language('tr')
        desktop = DummyDesktop()
        wm = VitreWindowManager(desktop)

        container = wm.open_app(
            app_id='vitre-settings',
            title=f"{_('Vitre Settings')} - {_('Control Center')}",
            content_factory=lambda: create_settings_widget(start_tab='language'),
            initial_size=QSize(1240, 720)
        )
        self.app.processEvents()

        self.assertEqual(container.title, "Vitre Ayarlar - Kontrol Merkezi")
        self.assertEqual(container.titlebar.title_lbl.text(), "Vitre Ayarlar - Kontrol Merkezi")

        content = container._content_widget
        self.assertEqual(content.sidebar_scroll.horizontalScrollBar().maximum(), 0)
        self.assertEqual(content.sidebar_scroll.horizontalScrollBar().value(), 0)

        # 1. Switch to Polish
        set_language('pl')
        self.app.processEvents()

        self.assertEqual(container.title, "Ustawienia Vitre - Centrum sterowania")
        self.assertEqual(container.titlebar.title_lbl.text(), "Ustawienia Vitre - Centrum sterowania")
        self.assertEqual(content.sidebar_scroll.horizontalScrollBar().maximum(), 0)
        self.assertEqual(content.sidebar_scroll.horizontalScrollBar().value(), 0)

        # Click all tabs and make sure hscroll never moves from 0
        for tid, btn in content._nav_buttons.items():
            btn.click()
            self.app.processEvents()
            self.assertEqual(content.sidebar_scroll.horizontalScrollBar().value(), 0, f"Tab {tid} shifted hscroll!")

        # 2. Switch to Arabic
        set_language('ar')
        self.app.processEvents()
        expected_ar = f"{_('Vitre Settings')} - {_('Control Center')}"
        self.assertEqual(container.title, expected_ar)
        self.assertEqual(container.titlebar.title_lbl.text(), expected_ar)
        self.assertEqual(content.sidebar_scroll.horizontalScrollBar().maximum(), 0)
        self.assertEqual(content.sidebar_scroll.horizontalScrollBar().value(), 0)

        # 3. Switch back to Turkish
        set_language('tr')
        self.app.processEvents()
        self.assertEqual(container.title, "Vitre Ayarlar - Kontrol Merkezi")
        self.assertEqual(container.titlebar.title_lbl.text(), "Vitre Ayarlar - Kontrol Merkezi")
        self.assertEqual(content.sidebar_scroll.horizontalScrollBar().maximum(), 0)
        self.assertEqual(content.sidebar_scroll.horizontalScrollBar().value(), 0)

if __name__ == '__main__':
    unittest.main()
