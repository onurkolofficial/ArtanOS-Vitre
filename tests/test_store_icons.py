import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_shell.core.config import config
from src.vitre_shell.theme import Theme
from src.vitre_store.window import create_store_widget

app = QApplication.instance() or QApplication(sys.argv)
theme = Theme(config)

store = create_store_widget(theme=theme)
store.resize(1040, 680)
store.show()
app.processEvents()

print("--- Inspecting Store Toolbar Buttons ---")
for btn in store.toolbar.findChildren(QPushButton):
    ic = btn.icon()
    print(f"Toolbar btn {btn.objectName()}: icon isNull={ic.isNull()}, iconSize={btn.iconSize()}")

print("\n--- Inspecting Store Sidebar Nav Buttons ---")
for btn in store.sidebar.findChildren(QPushButton):
    icon_lbl = btn.findChild(QLabel, "btnIcon")
    pm = icon_lbl.pixmap() if icon_lbl else None
    print(f"Sidebar btn cat={btn.property('category_val')}: icon_lbl={icon_lbl is not None}, pixmap isNull={pm.isNull() if pm else 'No pixmap'}")

print("\n--- Inspecting Discover View Cards ---")
print(f"Hero banner icon isNull={store.view_discover._hero_banner.icon_lbl.pixmap().isNull()}")
for card in store.view_discover._cards:
    pm = card.icon_lbl.pixmap()
    print(f"Card {card.app.id}: icon={card.app.icon}, pixmap isNull={pm.isNull() if pm else 'No pixmap'}, size={pm.size() if pm else None}")

print("\n--- Inspecting Category View Cards ---")
store._navigate_to_category(store.catalog.get_by_category(store.sidebar._current_category)[0].category if store.catalog.get_by_category(store.sidebar._current_category) else store.sidebar._current_category)
app.processEvents()
print(f"Category cards count: {len(store.view_category._cards)}")
for card in store.view_category._cards:
    pm = card.icon_lbl.pixmap()
    print(f"Cat Card {card.app.id}: icon={card.app.icon}, pixmap isNull={pm.isNull() if pm else 'No pixmap'}")

print("\n--- Inspecting Detail View ---")
store._navigate_to_detail(store.catalog.get_app("code"))
app.processEvents()
print(f"Detail view title={store.view_detail.title_lbl.text()}, icon isNull={store.view_detail.icon_lbl.pixmap().isNull() if hasattr(store.view_detail, 'icon_lbl') else 'no icon_lbl'}")
