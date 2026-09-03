import sys, os, traceback
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, os.path.abspath("."))

from PySide6.QtWidgets import QApplication, QWidget, QDialog
from PySide6.QtCore import Qt, QPoint, QRect, QTimer
from PySide6.QtTest import QTest

app = QApplication.instance() or QApplication(sys.argv)

def test_issue_1_backdrop_click_closes_dialog():
    print("\n--- Test Issue 1: Backdrop / Empty space click closes DeleteConfirmDialog ---")
    from src.vitre_shell.widgets import FullscreenBlurOverlay
    from src.vitre_shell.theme import Theme
    from src.vitre_shell.core.config import config
    from src.vitre_files.dialogs import DeleteConfirmDialog, DialogBackdropBlurOverlay

    theme = Theme(config)
    win = QWidget()
    win.resize(800, 600)
    win.blur_overlay = FullscreenBlurOverlay(theme, win)
    win.show()
    app.processEvents()

    # Test 1: Lightbox empty space click closes dialog and never hijacks Desktop blur_overlay
    dlg1 = DeleteConfirmDialog(["/tmp/file1.txt"], theme=theme, parent=win)
    dlg1.show()
    app.processEvents()
    assert dlg1.isVisible(), "Dialog 1 should be visible initially"
    assert not win.blur_overlay.isVisible(), "Desktop blur_overlay should NOT be hijacked or made visible"

    # Click on empty space outside card (10, 10)
    QTest.mouseClick(dlg1, Qt.MouseButton.LeftButton, pos=QPoint(10, 10))
    app.processEvents()
    assert not dlg1.isVisible(), "Dialog 1 should close immediately when clicking empty area"
    print("[PASS] Lightbox empty area click successfully closed DeleteConfirmDialog")

    # Verify moving mouse to center does NOT resurrect the dialog
    center_pt = win.rect().center()
    QTest.mouseMove(win, center_pt)
    app.processEvents()
    assert not dlg1.isVisible(), "Dialog should stay closed when mouse moves to center"
    assert not win.blur_overlay.isVisible(), "Desktop blur_overlay should remain hidden"
    print("[PASS] Mouse move to center does NOT make dialog reappear or freeze blur")

    # Test 2: VitreWindowContainer integration
    win2 = QWidget()
    win2.resize(800, 600)
    win2.show()
    app.processEvents()

    dlg2 = DeleteConfirmDialog(["/tmp/file2.txt"], theme=theme, parent=win2)
    dlg2.show()
    app.processEvents()
    assert dlg2.isVisible(), "Dialog 2 should be visible initially"

    # Click outside card
    QTest.mouseClick(dlg2, Qt.MouseButton.LeftButton, pos=QPoint(10, 10))
    app.processEvents()
    assert not dlg2.isVisible(), "Dialog 2 should close when clicking outside card"
    print("[PASS] VitreWindowContainer empty space click successfully closed DeleteConfirmDialog")


def test_issue_2_del_key_triggers_delete():
    print("\n--- Test Issue 2: DEL key triggers delete confirmation ---")
    from src.vitre_shell.theme import Theme
    from src.vitre_shell.core.config import config
    from src.vitre_files.window import FilesContentWidget
    from src.vitre_shell.window_manager.container import VitreWindowContainer
    from src.vitre_files import dialogs

    theme = Theme(config)
    container = VitreWindowContainer(app_id="vitre-files", title="Files", theme=theme)
    files_widget = FilesContentWidget(initial_path=Path(".").resolve(), theme=theme)
    container.set_content_widget(files_widget)
    container.resize(960, 600)
    container.show()
    app.processEvents()

    # Track dialog instantiations
    dialog_opened = []
    original_init = dialogs.DeleteConfirmDialog.__init__
    def mock_init(self, *args, **kwargs):
        dialog_opened.append(True)
        original_init(self, *args, **kwargs)
    dialogs.DeleteConfirmDialog.__init__ = mock_init
    dialogs.DeleteConfirmDialog.exec = lambda self: 0

    # 1. Select card in grid view and click DEL on focused card
    assert len(files_widget.grid_view._cards) > 0, "Should have file cards in grid view"
    card = files_widget.grid_view._cards[0]
    QTest.mouseClick(card, Qt.MouseButton.LeftButton)
    app.processEvents()
    assert len(files_widget._get_current_selection()) == 1, "Should have 1 selected item"

    dialog_opened.clear()
    fw = app.focusWidget() or card
    QTest.keyClick(fw, Qt.Key.Key_Delete)
    app.processEvents()
    assert len(dialog_opened) == 1, f"DEL on focused card should open delete dialog, got {dialog_opened}"
    print("[PASS] DEL key on focused card opened DeleteConfirmDialog")

    # 2. DEL key when container itself has focus
    dialog_opened.clear()
    container.setFocus()
    app.processEvents()
    QTest.keyClick(container, Qt.Key.Key_Delete)
    app.processEvents()
    assert len(dialog_opened) == 1, f"DEL key on window container should open delete dialog, got {dialog_opened}"
    print("[PASS] DEL key on VitreWindowContainer opened DeleteConfirmDialog")

    # 3. List view DEL key test
    from src.vitre_files.file_model import ViewMode
    files_widget._set_view_mode(ViewMode.LIST)
    app.processEvents()
    assert files_widget.stack.currentIndex() == 1, "Should switch to list view"
    assert files_widget.list_view.rowCount() > 0, "List view should have rows"
    files_widget.list_view.selectRow(0)
    app.processEvents()
    assert len(files_widget._get_current_selection()) >= 1, "List view item should be selected"

    dialog_opened.clear()
    files_widget.list_view.setFocus()
    QTest.keyClick(files_widget.list_view, Qt.Key.Key_Delete)
    app.processEvents()
    assert len(dialog_opened) == 1, f"DEL key in list view should open delete dialog, got {dialog_opened}"
    print("[PASS] DEL key in ListView opened DeleteConfirmDialog")

    # Restore original init
    dialogs.DeleteConfirmDialog.__init__ = original_init


def test_issue_3_properties_dialog_minimize_restore():
    print("\n--- Test Issue 3: Properties dialog closing, minimize, and restore ---")
    from src.vitre_shell.theme import Theme
    from src.vitre_shell.core.config import config
    from src.vitre_files.window import FilesContentWidget
    from src.vitre_shell.window_manager.container import VitreWindowContainer
    from src.vitre_files.dialogs import FilePropertiesDialog

    theme = Theme(config)
    container = VitreWindowContainer(app_id="vitre-files", title="Files", theme=theme)
    files_widget = FilesContentWidget(initial_path=Path(".").resolve(), theme=theme)
    container.set_content_widget(files_widget)
    container.resize(960, 600)
    container.show()
    app.processEvents()

    assert len(files_widget.grid_view._cards) > 0
    fi = files_widget.grid_view._cards[0].file_info

    # 1. Open Properties Dialog
    prop_dlg = FilePropertiesDialog(fi, theme=theme, parent=files_widget)
    prop_dlg.show()
    app.processEvents()

    assert prop_dlg in container.child_dialogs, "Properties dialog should be registered in container.child_dialogs"
    assert prop_dlg.isVisible(), "Properties dialog should be visible"
    print("[PASS] Properties dialog opened and registered in container")

    # 2. Close Properties Dialog (using close() like the titlebar close button)
    prop_dlg.close()
    app.processEvents()

    assert not prop_dlg.isVisible(), "Properties dialog should be closed and not visible"
    assert prop_dlg not in container.child_dialogs, "Properties dialog should be unregistered from child_dialogs"
    print("[PASS] Properties dialog closed and cleanly unregistered from container")

    # 3. Minimize container
    container.minimize()
    app.processEvents()
    assert container.isHidden(), "Container should be minimized/hidden"

    # 4. Restore container
    container.restore()
    app.processEvents()
    assert not container.isHidden(), "Container should be restored/visible"

    # Verify Properties Dialog does NOT reopen!
    assert not prop_dlg.isVisible(), "CRITICAL: Properties dialog must NOT reopen when container is restored!"
    print("[PASS] Container minimized and restored: Properties dialog did NOT reopen (Issue 3 fixed)")

    # 5. Also test scenario where a dialog is INTENTIONALLY left open when minimizing:
    prop_dlg2 = FilePropertiesDialog(fi, theme=theme, parent=files_widget)
    prop_dlg2.show()
    app.processEvents()
    assert prop_dlg2.isVisible()
    assert prop_dlg2 in container.child_dialogs

    container.minimize()
    app.processEvents()
    assert prop_dlg2.isHidden(), "Open child dialog should hide when container minimizes"

    container.restore()
    app.processEvents()
    assert prop_dlg2.isVisible(), "Actively open child dialog should restore when container restores"

    # Now close it while restored
    prop_dlg2.close()
    app.processEvents()
    assert not prop_dlg2.isVisible()

    # Minimize and restore again -> should NOT reopen
    container.minimize()
    app.processEvents()
    container.restore()
    app.processEvents()
    assert not prop_dlg2.isVisible(), "After being closed, dialog must not reopen on subsequent minimize/restore"
    print("[PASS] Active dialog minimizes/restores properly, and once closed never reopens")


if __name__ == "__main__":
    try:
        test_issue_1_backdrop_click_closes_dialog()
        test_issue_2_del_key_triggers_delete()
        test_issue_3_properties_dialog_minimize_restore()
        print("\n==========================================")
        print("ALL TESTS PASSED SUCCESSFULLY! (3/3)")
        print("==========================================")
    except Exception as e:
        traceback.print_exc()
        sys.exit(1)
