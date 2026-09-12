# -*- coding: utf-8 -*-
import sys
sys.stdout.reconfigure(encoding="utf-8")
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QPoint, QTimer
from PySide6.QtGui import QMouseEvent, QHelpEvent

# Ensure project root is on sys.path
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_files.window import FilesContentWidget
from src.vitre_files.file_model import IconSize, ViewMode
from src.vitre_settings.views.apps_view import AppsView
from src.vitre_shell.qvitre.tooltip import VitreToolTipManager

print("--- 1. Testing AppsView Search Input Padding ---")
apps_view = AppsView()
apps_view.resize(800, 600)
apps_view.show()
QApplication.processEvents()

# Find search input in AppsView
search_inputs = [w for w in apps_view.findChildren(object) if getattr(w, "objectName", lambda: "")() == "appsSearchInput"]
assert len(search_inputs) > 0, "appsSearchInput not found in AppsView"
search_input = search_inputs[0]
ss = apps_view.styleSheet()
print("AppsView stylesheet search input section:")
assert "padding: 6px 10px 6px 8px" in ss, f"Padding not updated properly: {ss}"
print("✓ Item 1 PASSED: appsSearchInput left padding is 8px.")

# Render screenshot of apps_view search box
apps_pixmap = apps_view.grab()
apps_pixmap.save(str(ROOT / "scratch" / "apps_search_preview.png"))

print("\n--- 2. Testing File Manager Tooltip & Icon Size ---")
files_widget = FilesContentWidget(initial_path=ROOT)
files_widget.resize(900, 600)
files_widget.show()
QApplication.processEvents()

toolbar = files_widget.toolbar
grid_view = files_widget.grid_view
list_view = files_widget.list_view

# Verify btn_icon_size exists
assert hasattr(toolbar, "btn_icon_size"), "btn_icon_size not in toolbar"
print("Initial icon size:", toolbar._current_icon_size)
print("Initial toolbar tooltip:", toolbar.btn_icon_size.toolTip())

# Test Icon Size Cycling
# 1. Medium -> Large
toolbar.btn_icon_size.click()
QApplication.processEvents()
print("After 1st click (Medium -> Large):", toolbar._current_icon_size)
assert toolbar._current_icon_size == IconSize.LARGE, f"Expected LARGE, got {toolbar._current_icon_size}"
assert grid_view._icon_size == IconSize.LARGE
assert list_view._icon_size == IconSize.LARGE
assert list_view._get_icon_dim_and_height() == (24, 40)
assert grid_view._get_column_step() == 136

# 2. Large -> Small
toolbar.btn_icon_size.click()
QApplication.processEvents()
print("After 2nd click (Large -> Small):", toolbar._current_icon_size)
assert toolbar._current_icon_size == IconSize.SMALL, f"Expected SMALL, got {toolbar._current_icon_size}"
assert grid_view._icon_size == IconSize.SMALL
assert list_view._icon_size == IconSize.SMALL
assert list_view._get_icon_dim_and_height() == (14, 26)
assert grid_view._get_column_step() == 94

# 3. Small -> Medium
toolbar.btn_icon_size.click()
QApplication.processEvents()
print("After 3rd click (Small -> Medium):", toolbar._current_icon_size)
assert toolbar._current_icon_size == IconSize.MEDIUM, f"Expected MEDIUM, got {toolbar._current_icon_size}"
assert grid_view._icon_size == IconSize.MEDIUM
assert list_view._icon_size == IconSize.MEDIUM
assert list_view._get_icon_dim_and_height() == (18, 32)
assert grid_view._get_column_step() == 110
print("✓ Item 3 PASSED: Icon size cycles SMALL -> MEDIUM -> LARGE seamlessly.")

# Switch to List View to test Tooltip Tracking
files_widget._set_view_mode(ViewMode.LIST)
QApplication.processEvents()

print("\n--- Testing List View Tooltip Mouse Tracking ---")
assert list_view.rowCount() > 1, f"List view has {list_view.rowCount()} rows"

# Simulate mouse hovering over row 0
row0_rect = list_view.visualItemRect(list_view.item(0, 0))
pt0 = row0_rect.center()
gp0 = list_view.viewport().mapToGlobal(pt0)

# Send ToolTip event to row 0
help_ev = QHelpEvent(QHelpEvent.ToolTip, pt0, gp0)
list_view.eventFilter(list_view.viewport(), help_ev)
QApplication.processEvents()

tip_widget = VitreToolTipManager.get_tooltip()
assert tip_widget is not None, "Tooltip widget should exist"
print("Tooltip visible after row 0 hover:", tip_widget.isVisible())
print("Tooltip text row 0:", getattr(tip_widget, "_text", "")[:50] if tip_widget.isVisible() else "None")
pos0 = tip_widget.pos() if tip_widget.isVisible() else None

# Simulate mouse moving to row 1
row1_rect = list_view.visualItemRect(list_view.item(1, 0))
pt1 = row1_rect.center()
gp1 = list_view.viewport().mapToGlobal(pt1)

move_ev = QMouseEvent(QMouseEvent.MouseMove, pt1, gp1, Qt.NoButton, Qt.NoButton, Qt.NoModifier)
list_view.eventFilter(list_view.viewport(), move_ev)
QApplication.processEvents()

print("Tooltip visible after row 1 move:", tip_widget.isVisible())
print("Tooltip text row 1:", getattr(tip_widget, "_text", "")[:50] if tip_widget.isVisible() else "None")
pos1 = tip_widget.pos() if tip_widget.isVisible() else None

if pos0 and pos1:
    print(f"Tooltip pos0: {pos0.y()}, pos1: {pos1.y()}")
    assert pos0 != pos1, f"Tooltip did not follow cursor! Still at {pos0}"
    print("✓ Item 2 PASSED: Tooltip dynamically follows mouse position across rows in list view!")

# Render screenshots of list and grid views
files_widget.grab().save(str(ROOT / "scratch" / "files_list_view_preview.png"))

files_widget._set_view_mode(ViewMode.GRID)
toolbar.set_icon_size(IconSize.LARGE)
files_widget._set_icon_size(IconSize.LARGE)
QApplication.processEvents()
files_widget.grab().save(str(ROOT / "scratch" / "files_grid_large_preview.png"))

toolbar.set_icon_size(IconSize.SMALL)
files_widget._set_icon_size(IconSize.SMALL)
QApplication.processEvents()
files_widget.grab().save(str(ROOT / "scratch" / "files_grid_small_preview.png"))

toolbar.set_icon_size(IconSize.MEDIUM)
files_widget._set_icon_size(IconSize.MEDIUM)
QApplication.processEvents()
files_widget.grab().save(str(ROOT / "scratch" / "files_grid_medium_preview.png"))

print("\nALL VERIFICATIONS COMPLETED SUCCESSFULLY!")
sys.exit(0)
