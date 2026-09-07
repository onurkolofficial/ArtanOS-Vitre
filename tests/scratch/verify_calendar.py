import os
import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QDate, Qt

# Set app environment
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtGui import QFont
from src.vitre_shell.core.config import config
from src.vitre_shell.theme import Theme
from src.vitre_shell.widgets import (
    CalendarFlyout, VIEW_DAYS, VIEW_MONTHS, VIEW_YEARS
)
from src.vitre_shell import i18n

def main():
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))

    theme = Theme(config)
    theme.apply(app)
    cal = CalendarFlyout(theme)
    cal.show()

    out_dir = Path(r"C:\Users\onurk\.gemini\antigravity-ide\brain\9a03c909-dc28-4661-98ed-3efcd78691b8")

    # Set date to 2026-09-07 as per screenshots
    cal.current_date = QDate(2026, 9, 7)
    cal.selected_date = QDate(2026, 9, 7)
    cal.view_date = QDate(2026, 9, 1)

    # 1. Day View (English - matching image 1)
    i18n.set_language("en")
    cal.view_mode = VIEW_DAYS
    cal.selected_date = QDate(2026, 9, 19)
    cal._update_view()
    app.processEvents()
    pix_days_en = cal.grab()
    pix_days_en.save(str(out_dir / "calendar_days_en.png"))
    print("Saved calendar_days_en.png")

    # 2. Day View (Turkish)
    i18n.set_language("tr")
    cal.view_mode = VIEW_DAYS
    cal.selected_date = QDate(2026, 9, 7)
    cal._update_view()
    app.processEvents()
    pix_days_tr = cal.grab()
    pix_days_tr.save(str(out_dir / "calendar_days_tr.png"))
    print("Saved calendar_days_tr.png")

    # 3. Month View (Turkish - matching image 2)
    cal.view_mode = VIEW_MONTHS
    cal._update_view()
    app.processEvents()
    pix_months = cal.grab()
    pix_months.save(str(out_dir / "calendar_months_view.png"))
    print("Saved calendar_months_view.png")

    # 4. Year View (Turkish - matching image 3)
    cal.view_mode = VIEW_YEARS
    cal._update_view()
    app.processEvents()
    pix_years = cal.grab()
    pix_years.save(str(out_dir / "calendar_years_view.png"))
    print("Saved calendar_years_view.png")

    # 5. Test interaction: Click header from Days
    cal.view_mode = VIEW_DAYS
    cal._update_view()
    assert cal.view_mode == VIEW_DAYS
    cal.btn_header.click()
    assert cal.view_mode == VIEW_MONTHS, f"Expected VIEW_MONTHS, got {cal.view_mode}"
    print("Click header in Days -> successfully switched to Months")

    # Click header from Months
    cal.btn_header.click()
    assert cal.view_mode == VIEW_YEARS, f"Expected VIEW_YEARS, got {cal.view_mode}"
    print("Click header in Months -> successfully switched to Years")

    # Click year 2024
    cal._select_year(2024)
    assert cal.view_mode == VIEW_MONTHS
    assert cal.view_date.year() == 2024
    print("Select year 2024 -> successfully switched to Months with year 2024")

    # Click month 5 (Mayıs)
    cal._select_month(5)
    assert cal.view_mode == VIEW_DAYS
    assert cal.view_date.year() == 2024
    assert cal.view_date.month() == 5
    print("Select month 5 -> successfully switched to Days with May 2024")

    # Click Today
    cal.btn_today.click()
    assert cal.view_mode == VIEW_DAYS
    assert cal.view_date.year() == QDate.currentDate().year()
    assert cal.view_date.month() == QDate.currentDate().month()
    print("Click Today -> successfully reset to current date in Days view")

    print("All calendar checks passed successfully!")

if __name__ == "__main__":
    main()
