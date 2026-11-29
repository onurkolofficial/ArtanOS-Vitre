"""
Vitre Settings - Storage Management View (Depolama Ayarları)
Comprehensive disk capacity monitoring, categorized file breakdown,
installed applications footprint, and storage cleanup utilities.
"""

import os
import sys
import shutil
from pathlib import Path
from typing import Optional, List, Dict, Any

from PySide6.QtWidgets import (
    QPushButton, QWidget, QLabel, QFrame,
    QProgressBar, QComboBox, QSizePolicy, QApplication, QToolTip, QGridLayout
)
from PySide6.QtCore import Qt, Signal, QThread, QTimer, QRectF, QSize, QPoint
from PySide6.QtGui import (
    QPainter, QColor, QPainterPath, QPen, QBrush, QFont, QCursor, QPixmap
)

from src.vitre_ui import (
    VitreLayout, VitreRow, VitreColumn, VitreButton, VitreText
)
from src.vitre_settings.layouts.cards import SettingCard, SettingRow, StatusBadge
from src.vitre_settings.core.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.services.apps_manager import apps_manager
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.dialogs.alert import VitreAlert
from src.vitre_locales import _, subscribe as vl_subscribe, unsubscribe as vl_unsubscribe


def format_bytes(val: int) -> str:
    """Formats bytes to localized human-readable string."""
    if val <= 0:
        return "0 B"
    if val < 1024:
        return f"{val} B"
    elif val < 1024 * 1024:
        return f"{val / 1024:.1f} KB"
    elif val < 1024 * 1024 * 1024:
        return f"{val / (1024 * 1024):.1f} MB"
    else:
        return f"{val / (1024 * 1024 * 1024):.2f} GB"


def get_available_drives() -> List[Dict[str, Any]]:
    """
    Discovers mounted disk drives / partitions with usage statistics.
    Returns list of drive info dictionaries.
    """
    drives = []
    seen_mounts = set()

    # Try psutil if available
    try:
        import psutil
        for part in psutil.disk_partitions(all=False):
            mount = part.mountpoint
            if not mount or mount in seen_mounts:
                continue
            # Skip read-only, loop, and special pseudo-filesystems
            if "cdrom" in mount.lower() or "snap" in mount.lower():
                continue
            try:
                usage = shutil.disk_usage(mount)
                if usage.total <= 0:
                    continue
                seen_mounts.add(mount)
                
                # Determine friendly display label
                if mount == "/":
                    label = f"{_('System Drive')} (/)"
                elif sys.platform.startswith("win") and (":\\" in mount or ":/" in mount):
                    label = f"{_('Drive')} {mount[:2]}"
                else:
                    label = f"{Path(mount).name or mount} ({mount})"

                drives.append({
                    "mount": mount,
                    "label": label,
                    "fs_type": part.fstype or ("NTFS" if sys.platform.startswith("win") else "ext4"),
                    "total": usage.total,
                    "used": usage.used,
                    "free": usage.free,
                    "percent": round((usage.used / max(1, usage.total)) * 100, 1),
                })
            except Exception:
                continue
    except Exception:
        pass

    # Standard fallback if psutil was unavailable or yielded nothing
    if not drives:
        root_path = "/" if sys.platform.startswith("linux") else "C:\\"
        try:
            usage = shutil.disk_usage(root_path)
            drives.append({
                "mount": root_path,
                "label": f"{_('System Drive')} ({root_path})",
                "fs_type": "ext4" if sys.platform.startswith("linux") else "NTFS",
                "total": usage.total,
                "used": usage.used,
                "free": usage.free,
                "percent": round((usage.used / max(1, usage.total)) * 100, 1),
            })
        except Exception:
            # No readable local filesystem: return an empty list so the UI can
            # show an explicit empty state instead of inventing a fake disk.
            pass

    return drives


class StorageScannerWorker(QThread):
    """
    Background worker that asynchronously calculates folder and installed app sizes.
    Ensures zero UI freezing even on deep directory trees.
    """
    scan_finished = Signal(dict)

    def __init__(self, mount_point: str, parent=None):
        super().__init__(parent)
        self.mount_point = mount_point
        self._is_aborted = False

    def abort(self):
        self._is_aborted = True

    def _calc_dir_size(self, path: Path, max_depth: int = 3, max_files: int = 1500) -> int:
        if self._is_aborted or not path.exists():
            return 0
        total = 0
        file_count = 0
        try:
            if path.is_file():
                return path.stat().st_size
            stack = [(path, 0)]
            while stack and not self._is_aborted and file_count < max_files:
                curr, depth = stack.pop()
                try:
                    with os.scandir(curr) as it:
                        for entry in it:
                            if self._is_aborted or file_count >= max_files:
                                break
                            try:
                                if entry.is_dir(follow_symlinks=False):
                                    if depth < max_depth:
                                        stack.append((Path(entry.path), depth + 1))
                                elif entry.is_file(follow_symlinks=False):
                                    total += entry.stat().st_size
                                    file_count += 1
                            except Exception:
                                pass
                except Exception:
                    pass
        except Exception:
            pass
        return total

    def run(self):
        # 1. Drive overall usage
        try:
            u = shutil.disk_usage(self.mount_point)
            total_disk = u.total
            used_disk = u.used
            free_disk = u.free
        except Exception:
            total_disk = used_disk = free_disk = 0

        home = Path.home()

        # 2. Standard user directory paths
        doc_paths = [home / "Documents", home / "Belgeler"]
        pic_paths = [home / "Pictures", home / "Resimler"]
        vid_paths = [home / "Videos", home / "Videolar"]
        mus_paths = [home / "Music", home / "Müzik"]
        down_paths = [home / "Downloads", home / "İndirilenler"]
        cache_paths = [home / ".cache"]

        def _first_valid(paths: List[Path]) -> Path:
            for p in paths:
                if p.exists():
                    return p
            return paths[0]

        docs_bytes = self._calc_dir_size(_first_valid(doc_paths))
        pics_bytes = self._calc_dir_size(_first_valid(pic_paths))
        vids_bytes = self._calc_dir_size(_first_valid(vid_paths))
        mus_bytes = self._calc_dir_size(_first_valid(mus_paths))
        down_bytes = self._calc_dir_size(_first_valid(down_paths))
        cache_bytes = self._calc_dir_size(_first_valid(cache_paths))

        if self._is_aborted:
            return

        # 3. Installed applications footprint & top space consumers
        all_apps = apps_manager.get_all_apps(include_disabled=True)
        top_apps = []
        apps_total_bytes = 0

        for app in all_apps:
            if self._is_aborted:
                return
            app_total = 0
            path_str = app.get("path", "")
            if path_str and os.path.exists(path_str):
                try:
                    app_total += os.path.getsize(path_str)
                except Exception:
                    pass
            clean_id = app.get("id", "").lower().replace(".desktop", "").strip()
            cfg_dir = home / ".config" / clean_id
            if cfg_dir.exists():
                app_total += self._calc_dir_size(cfg_dir, max_depth=1, max_files=200)
            cache_dir = home / ".cache" / clean_id
            if cache_dir.exists():
                app_total += self._calc_dir_size(cache_dir, max_depth=1, max_files=200)

            apps_total_bytes += app_total
            if app_total > 0:
                top_apps.append({
                    "id": app.get("id", ""),
                    "name": app.get("name", "App"),
                    "icon": app.get("icon", ""),
                    "category": app.get("category_display", ""),
                    "size_bytes": app_total,
                })

        # Sort top apps descending
        top_apps.sort(key=lambda x: x["size_bytes"], reverse=True)

        # 4. System Files (remaining used space that is not in user dirs/apps)
        user_known = docs_bytes + pics_bytes + vids_bytes + mus_bytes + down_bytes + cache_bytes + apps_total_bytes
        system_bytes = max(0, used_disk - user_known)

        data = {
            "disk": {
                "total": total_disk,
                "used": used_disk,
                "free": free_disk,
                "percent": round((used_disk / max(1, total_disk)) * 100, 1),
            },
            "categories": {
                "apps": apps_total_bytes,
                "system": system_bytes,
                "docs": docs_bytes,
                "pics": pics_bytes,
                "vids": vids_bytes,
                "mus": mus_bytes,
                "downloads": down_bytes,
                "cache": cache_bytes,
            },
            "top_apps": top_apps[:6],
        }

        if not self._is_aborted:
            self.scan_finished.emit(data)


class StorageBarWidget(QWidget):
    """
    Modern multi-segment horizontal bar displaying categorized disk usage.
    Features rounded corners, segment hover tooltips, and crisp color delineation.
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self.setFixedHeight(22)
        self.setMouseTracking(True)
        self._segments = []
        self._total_bytes = 1
        self._hover_index = -1

    def set_data(self, segments: List[Dict[str, Any]], total_bytes: int):
        self._segments = segments
        self._total_bytes = max(1, total_bytes)
        self.update()

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        tokens = get_theme_tokens(self.theme)
        is_light = tokens["is_light"]

        w = self.width()
        h = self.height()
        radius = 7.0

        # Clip path for rounded container
        clip_path = QPainterPath()
        clip_path.addRoundedRect(QRectF(0, 0, w, h), radius, radius)
        painter.setClipPath(clip_path)

        # Background track
        bg_col = QColor(0, 0, 0, 20) if is_light else QColor(255, 255, 255, 14)
        painter.fillRect(0, 0, w, h, bg_col)

        if not self._segments or self._total_bytes <= 0:
            return

        current_x = 0.0
        for idx, seg in enumerate(self._segments):
            size = seg.get("bytes", 0)
            if size <= 0:
                continue
            seg_w = (size / self._total_bytes) * w
            seg_w = max(2.0, seg_w)

            color = QColor(seg.get("color", "#38bdf8"))
            if idx == self._hover_index:
                color = color.lighter(115)

            painter.fillRect(QRectF(current_x, 0, seg_w, h), color)

            # Subtle segment separator
            painter.setPen(QPen(QColor(0, 0, 0, 45) if is_light else QColor(0, 0, 0, 80), 1))
            painter.drawLine(int(current_x + seg_w), 0, int(current_x + seg_w), h)

            current_x += seg_w
            if current_x >= w:
                break

        # Border
        painter.setClipping(False)
        border_col = QColor(0, 0, 0, 30) if is_light else QColor(255, 255, 255, 25)
        painter.setPen(QPen(border_col, 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), radius, radius)

    def mouseMoveEvent(self, event):
        pos_x = event.position().x() if hasattr(event, "position") else event.x()
        w = max(1, self.width())

        current_x = 0.0
        found_idx = -1
        for idx, seg in enumerate(self._segments):
            size = seg.get("bytes", 0)
            if size <= 0:
                continue
            seg_w = (size / self._total_bytes) * w
            if current_x <= pos_x <= current_x + seg_w:
                found_idx = idx
                label = seg.get("label", "")
                size_str = format_bytes(size)
                pct = (size / self._total_bytes) * 100
                QToolTip.showText(event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos(), f"{label}: {size_str} ({pct:.1f}%)", self)
                break
            current_x += seg_w

        if found_idx != self._hover_index:
            self._hover_index = found_idx
            self.update()

    def leaveEvent(self, event):
        self._hover_index = -1
        self.update()


class CategoryRowWidget(QWidget):
    """
    Interactive row displaying category color pill, icon, title, progress meter, and formatted size.
    """
    action_clicked = Signal()

    def __init__(self, cat_key: str, icon_name: str, color_hex: str, title: str,
                 action_btn_text: str = "", theme=None, parent=None):
        super().__init__(parent)
        self.cat_key = cat_key
        self.icon_name = icon_name
        self.color_hex = color_hex
        self.raw_title = title
        self.theme = theme
        self.current_bytes = 0

        layout = VitreLayout.horizontal(self, spacing=8, margins=(2, 6, 2, 6))

        # 1. Color Indicator Dot
        self.dot = QFrame()
        self.dot.setFixedSize(10, 10)
        self.dot.setStyleSheet(f"background-color: {color_hex}; border-radius: 5px;")
        layout.addWidget(self.dot)

        # 2. Category Icon
        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(22, 22)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, color_hex, 18))
        layout.addWidget(self.icon_lbl)

        # 3. Title & Description
        title_box = VitreLayout.vertical(spacing=1)
        self.title_lbl = QLabel(title)
        self.title_lbl.setWordWrap(True)
        self.title_lbl.setStyleSheet("font-size: 13px; font-weight: 600; background: transparent; border: none;")
        self.title_lbl.setMinimumWidth(0)
        title_box.addWidget(self.title_lbl)
        layout.addLayout(title_box, 2)

        # 4. Proportional Progress Bar
        self.prog_bar = QProgressBar()
        self.prog_bar.setRange(0, 100)
        self.prog_bar.setValue(0)
        self.prog_bar.setTextVisible(False)
        self.prog_bar.setFixedHeight(6)
        self.prog_bar.setMinimumWidth(50)
        self.prog_bar.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.prog_bar.setStyleSheet(f"""
            QProgressBar {{
                background: rgba(255, 255, 255, 0.08);
                border: none;
                border-radius: 3px;
            }}
            QProgressBar::chunk {{
                background: {color_hex};
                border-radius: 3px;
            }}
        """)
        layout.addWidget(self.prog_bar, 3)

        # 5. Formatted Size Label
        self.size_lbl = QLabel("0 B")
        self.size_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.size_lbl.setStyleSheet("font-size: 12.5px; font-weight: 700; background: transparent; border: none;")
        self.size_lbl.setFixedWidth(72)
        layout.addWidget(self.size_lbl)

        # 6. Percentage Pill
        self.pct_pill = QLabel("0.0%")
        self.pct_pill.setAlignment(Qt.AlignCenter)
        self.pct_pill.setFixedWidth(46)
        layout.addWidget(self.pct_pill)

        # 7. Optional Action Button (e.g., Clean or Manage)
        if action_btn_text:
            self.action_btn = QPushButton(action_btn_text)
            self.action_btn.setCursor(Qt.PointingHandCursor)
            self.action_btn.setFixedHeight(26)
            self.action_btn.setStyleSheet(f"""
                QPushButton {{
                    background: rgba(56, 189, 248, 0.12);
                    color: #38bdf8;
                    border: 1px solid rgba(56, 189, 248, 0.28);
                    border-radius: 6px;
                    padding: 0 10px;
                    font-size: 11.5px;
                    font-weight: 600;
                }}
                QPushButton:hover {{
                    background: rgba(56, 189, 248, 0.22);
                    color: #ffffff;
                }}
            """)
            self.action_btn.clicked.connect(self.action_clicked.emit)
            layout.addWidget(self.action_btn)
        else:
            self.action_btn = None

        self.update_theme(self.theme)

    def set_values(self, cat_bytes: int, total_used_bytes: int):
        self.current_bytes = cat_bytes
        self.size_lbl.setText(format_bytes(cat_bytes))
        pct = (cat_bytes / max(1, total_used_bytes)) * 100
        self.pct_pill.setText(f"{pct:.1f}%")
        self.prog_bar.setValue(int(min(100, pct)))

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)
        is_light = tokens["is_light"]

        self.title_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        self.size_lbl.setStyleSheet(f"font-size: 12.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")

        track_bg = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.10)"
        self.prog_bar.setStyleSheet(f"""
            QProgressBar {{
                background: {track_bg};
                border: none;
                border-radius: 3px;
            }}
            QProgressBar::chunk {{
                background: {self.color_hex};
                border-radius: 3px;
            }}
        """)

        pill_bg = "rgba(0, 0, 0, 0.05)" if is_light else "rgba(255, 255, 255, 0.06)"
        pill_border = tokens["card_border"]
        self.pct_pill.setStyleSheet(f"""
            background: {pill_bg};
            border: 1px solid {pill_border};
            border-radius: 6px;
            padding: 2px 6px;
            font-size: 11px;
            font-weight: 600;
            color: {tokens['text_secondary']};
        """)


class TopAppRowWidget(QWidget):
    """
    Compact row representing a space-consuming application.
    """
    clicked = Signal(str)

    def __init__(self, app_id: str, name: str, icon_name: str, category: str, size_bytes: int, theme=None, parent=None):
        super().__init__(parent)
        self.app_id = app_id
        self.theme = theme
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(44)

        layout = VitreLayout.horizontal(self, spacing=10, margins=(6, 4, 6, 4))

        # App Icon
        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(28, 28)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name or "application-x-executable", "#38bdf8", 22))
        layout.addWidget(self.icon_lbl)

        # Name and category
        text_box = VitreLayout.vertical(spacing=1)
        self.name_lbl = QLabel(name)
        self.name_lbl.setStyleSheet("font-size: 13px; font-weight: 600; background: transparent; border: none;")
        text_box.addWidget(self.name_lbl)

        if category:
            self.cat_lbl = QLabel(category)
            self.cat_lbl.setStyleSheet("font-size: 10.5px; color: #94a3b8; background: transparent; border: none;")
            text_box.addWidget(self.cat_lbl)
        layout.addLayout(text_box, 1)

        # Size pill
        self.size_pill = QLabel(format_bytes(size_bytes))
        self.size_pill.setStyleSheet("""
            background: rgba(56, 189, 248, 0.10);
            border: 1px solid rgba(56, 189, 248, 0.25);
            border-radius: 6px;
            padding: 3px 8px;
            font-size: 11.5px;
            font-weight: 700;
            color: #38bdf8;
        """)
        layout.addWidget(self.size_pill)

        self.update_theme(self.theme)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)
        self.name_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.app_id)


class StorageView(QWidget):
    """
    Main Vitre Storage View (Depolama):
    - Real-time disk capacity overview with drive switcher
    - Multi-segmented color capacity bar
    - Categorized file type and app distribution list
    - Top space-consuming applications
    - Cache cleanup and storage maintenance actions
    """
    navigate_to_apps = Signal()
    navigate_to_app = Signal(str)

    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self._worker: Optional[StorageScannerWorker] = None
        self._drives: List[Dict[str, Any]] = []
        self._current_drive_idx = 0
        self._category_rows: Dict[str, CategoryRowWidget] = {}
        self._top_app_rows: List[TopAppRowWidget] = []

        self._init_ui()
        vl_subscribe(self.retranslate_ui)
        self.refresh_storage()

    def _init_ui(self):
        main_layout = VitreLayout.vertical(self, spacing=16, margins=(16, 16, 16, 24))

        tokens = get_theme_tokens(self.theme)

        # -------------------------------------------------------------------
        # 1. Header Row
        # -------------------------------------------------------------------
        header_row = VitreLayout.horizontal(spacing=12)

        header_icon = QLabel()
        header_icon.setFixedSize(36, 36)
        header_icon.setAlignment(Qt.AlignCenter)
        header_icon.setPixmap(SvgIconHelper.pixmap("storage", "#38bdf8", 28))
        header_row.addWidget(header_icon)

        title_box = VitreLayout.vertical(spacing=2)
        self.page_title = QLabel(_("Storage"))
        self.page_title.setStyleSheet(f"font-size: 20px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        title_box.addWidget(self.page_title)

        self.page_sub = QLabel(_("Manage disk space, installed applications, and file categories"))
        self.page_sub.setWordWrap(True)
        self.page_sub.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        title_box.addWidget(self.page_sub)
        header_row.addLayout(title_box, 1)

        # Refresh Button
        self.btn_refresh = QPushButton(f" {_('Refresh')}")
        self.btn_refresh.setIcon(SvgIconHelper.fixed_icon("refresh", tokens['text_main'], 13))
        self.btn_refresh.setCursor(Qt.PointingHandCursor)
        self.btn_refresh.setFixedHeight(32)
        self.btn_refresh.setStyleSheet(f"""
            QPushButton {{
                background: {tokens['btn_bg']};
                border: 1px solid {tokens['btn_border']};
                border-radius: 8px;
                padding: 0 14px;
                font-size: 12px;
                font-weight: 600;
                color: {tokens['text_main']};
            }}
            QPushButton:hover {{
                background: {tokens['btn_hover_bg']};
            }}
        """)
        self.btn_refresh.clicked.connect(self.refresh_storage)
        header_row.addWidget(self.btn_refresh)
        main_layout.addLayout(header_row)

        # -------------------------------------------------------------------
        # 2. Drive Overview Card (Capacity & Multi-Segment Meter)
        # -------------------------------------------------------------------
        self.drive_card = SettingCard(theme=self.theme)
        dc_layout = VitreLayout.vertical(spacing=12, margins=(6, 6, 6, 6))

        # Top Drive Header Row
        drive_top = VitreLayout.horizontal(spacing=14)

        self.drive_icon_badge = QLabel()
        self.drive_icon_badge.setFixedSize(48, 48)
        self.drive_icon_badge.setAlignment(Qt.AlignCenter)
        self.drive_icon_badge.setStyleSheet("""
            background: rgba(56, 189, 248, 0.12);
            border: 1px solid rgba(56, 189, 248, 0.28);
            border-radius: 10px;
        """)
        self.drive_icon_badge.setPixmap(SvgIconHelper.pixmap("storage", "#38bdf8", 26))
        drive_top.addWidget(self.drive_icon_badge)

        dt_info = VitreLayout.vertical(spacing=3)

        self.drive_name_lbl = QLabel(_("System Drive"))
        self.drive_name_lbl.setWordWrap(True)
        self.drive_name_lbl.setMinimumWidth(0)
        self.drive_name_lbl.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        dt_info.addWidget(self.drive_name_lbl)

        self.drive_stats_lbl = QLabel("0 GB / 0 GB")
        self.drive_stats_lbl.setWordWrap(True)
        self.drive_stats_lbl.setMinimumWidth(0)
        self.drive_stats_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        dt_info.addWidget(self.drive_stats_lbl)
        drive_top.addLayout(dt_info, 1)

        # Drive selector combo (visible if multiple drives exist)
        self.drive_combo = QComboBox()
        self.drive_combo.setCursor(Qt.PointingHandCursor)
        self.drive_combo.setFixedHeight(30)
        self.drive_combo.currentIndexChanged.connect(self._on_drive_changed)
        self.drive_combo.setVisible(False)
        drive_top.addWidget(self.drive_combo)

        # Free space badge
        self.free_badge = StatusBadge("0 GB", variant="info", theme=self.theme)
        drive_top.addWidget(self.free_badge)
        dc_layout.addLayout(drive_top)

        # Multi-segment Graphical Bar
        self.storage_bar = StorageBarWidget(theme=self.theme)
        dc_layout.addWidget(self.storage_bar)

        # Legend strip below the bar (2-column grid so it fits narrow windows)
        self.legend_layout = QGridLayout()
        self.legend_layout.setContentsMargins(4, 2, 4, 2)
        self.legend_layout.setHorizontalSpacing(14)
        self.legend_layout.setVerticalSpacing(4)
        dc_layout.addLayout(self.legend_layout)

        self.drive_card.layout().addLayout(dc_layout)
        main_layout.addWidget(self.drive_card)

        # -------------------------------------------------------------------
        # 3. Categorized Breakdown Card
        # -------------------------------------------------------------------
        self.cat_header_lbl = QLabel(_("Storage Breakdown"))
        self.cat_header_lbl.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        main_layout.addWidget(self.cat_header_lbl)

        self.cat_card = SettingCard(theme=self.theme)

        # Definitions of categories: (key, icon, color, title, action_btn_text)
        self.cat_defs = [
            ("apps", "grid", "#38bdf8", _("Installed Applications"), _("Manage")),
            ("system", "sysman", "#a855f7", _("System Files"), ""),
            ("docs", "document", "#10b981", _("Documents"), ""),
            ("pics", "image", "#f59e0b", _("Pictures"), ""),
            ("vids", "camera-video", "#ec4899", _("Videos"), ""),
            ("mus", "volume_high", "#06b6d4", _("Music"), ""),
            ("downloads", "arrow_down", "#f97316", _("Downloads"), ""),
            ("cache", "trash", "#64748b", _("Cache & Temporary"), _("Clear")),
        ]

        for idx, (cat_key, icon_name, color_hex, title, action_txt) in enumerate(self.cat_defs):
            if idx > 0:
                self.cat_card.add_separator()
            row = CategoryRowWidget(
                cat_key=cat_key,
                icon_name=icon_name,
                color_hex=color_hex,
                title=title,
                action_btn_text=action_txt,
                theme=self.theme
            )
            if cat_key == "apps":
                row.action_clicked.connect(self.navigate_to_apps.emit)
            elif cat_key == "cache":
                row.action_clicked.connect(self._action_clear_temp_cache)
            self._category_rows[cat_key] = row
            self.cat_card.add_widget(row)

        main_layout.addWidget(self.cat_card)

        # -------------------------------------------------------------------
        # 4. Top Space-Consuming Applications Card
        # -------------------------------------------------------------------
        apps_sec_row = VitreLayout.horizontal()
        self.top_apps_header = QLabel(_("Top Space-Consuming Applications"))
        self.top_apps_header.setWordWrap(True)
        self.top_apps_header.setMinimumWidth(0)
        self.top_apps_header.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        apps_sec_row.addWidget(self.top_apps_header)
        apps_sec_row.addStretch(1)

        self.btn_all_apps = QPushButton(f"{_('Manage')} →")
        self.btn_all_apps.setCursor(Qt.PointingHandCursor)
        self.btn_all_apps.setFixedHeight(28)
        self.btn_all_apps.setStyleSheet("""
            QPushButton {
                background: transparent;
                color: #38bdf8;
                border: none;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                text-decoration: underline;
                color: #60a5fa;
            }
        """)
        self.btn_all_apps.clicked.connect(self.navigate_to_apps.emit)
        apps_sec_row.addWidget(self.btn_all_apps)
        main_layout.addLayout(apps_sec_row)

        self.top_apps_card = SettingCard(theme=self.theme)
        self.top_apps_layout = VitreLayout.vertical(spacing=4, margins=(4, 4, 4, 4))
        self.top_apps_card.layout().addLayout(self.top_apps_layout)
        main_layout.addWidget(self.top_apps_card)

        # -------------------------------------------------------------------
        # 5. Quick Maintenance Card
        # -------------------------------------------------------------------
        self.maint_header = QLabel(_("Storage Maintenance"))
        self.maint_header.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        main_layout.addWidget(self.maint_header)

        self.maint_card = SettingCard(theme=self.theme)

        self.btn_clean_all = QPushButton(_("Clear"))
        self.btn_clean_all.setIcon(SvgIconHelper.fixed_icon("trash", "#ffffff", 13))
        self.btn_clean_all.setCursor(Qt.PointingHandCursor)
        self.btn_clean_all.setFixedHeight(30)
        self.btn_clean_all.setStyleSheet("""
            QPushButton {
                background: #ef4444;
                color: #ffffff;
                border: 1px solid #dc2626;
                border-radius: 6px;
                padding: 0 14px;
                font-weight: 600;
                font-size: 11.5px;
            }
            QPushButton:hover {
                background: #dc2626;
            }
        """)
        self.btn_clean_all.clicked.connect(self._action_clear_temp_cache)

        self.row_maint_clean = SettingRow(
            _("Clear Temporary Files"),
            _("Free up storage by clearing application caches, logs, and temp files"),
            widget=self.btn_clean_all,
            theme=self.theme
        )
        self.row_maint_clean.title_lbl.setWordWrap(True)
        self.row_maint_clean.title_lbl.setMinimumWidth(0)
        self.maint_card.add_widget(self.row_maint_clean)
        self.maint_card.add_separator()

        self.btn_maint_apps = QPushButton(_("Manage"))
        self.btn_maint_apps.setIcon(SvgIconHelper.fixed_icon("grid", "#38bdf8", 13))
        self.btn_maint_apps.setCursor(Qt.PointingHandCursor)
        self.btn_maint_apps.setFixedHeight(30)
        self.btn_maint_apps.setStyleSheet("""
            QPushButton {
                background: rgba(56, 189, 248, 0.12);
                color: #38bdf8;
                border: 1px solid rgba(56, 189, 248, 0.28);
                border-radius: 6px;
                padding: 0 14px;
                font-weight: 600;
                font-size: 11.5px;
            }
            QPushButton:hover {
                background: rgba(56, 189, 248, 0.22);
                color: #ffffff;
            }
        """)
        self.btn_maint_apps.clicked.connect(self.navigate_to_apps.emit)

        self.row_maint_apps = SettingRow(
            _("Installed Applications"),
            _("View all installed packages, disable background services, or uninstall software"),
            widget=self.btn_maint_apps,
            theme=self.theme
        )
        self.row_maint_apps.title_lbl.setWordWrap(True)
        self.row_maint_apps.title_lbl.setMinimumWidth(0)
        self.maint_card.add_widget(self.row_maint_apps)

        main_layout.addWidget(self.maint_card)
        main_layout.addStretch(1)

    # -----------------------------------------------------------------------
    # Scanning & Data Population
    # -----------------------------------------------------------------------
    def refresh_storage(self):
        """Scans disk devices and kicks off asynchronous deep analysis."""
        self._drives = get_available_drives()
        if not self._drives:
            self._show_no_drive_state()
            return

        # Setup drive combo box if multiple
        self.drive_combo.blockSignals(True)
        self.drive_combo.clear()
        for d in self._drives:
            self.drive_combo.addItem(f"{d['label']} ({format_bytes(d['total'])})", d['mount'])
        self.drive_combo.setVisible(len(self._drives) > 1)
        self.drive_combo.blockSignals(False)

        current_drive = self._drives[min(self._current_drive_idx, len(self._drives) - 1)]

        # Immediate fast display
        self._populate_drive_header(current_drive)

        # Cancel previous worker if running
        if self._worker and self._worker.isRunning():
            self._worker.abort()
            self._worker.wait(100)

        # Launch non-blocking background scanner
        self._worker = StorageScannerWorker(current_drive["mount"], parent=self)
        self._worker.scan_finished.connect(self._on_scan_finished)
        self._worker.start()

    def _show_no_drive_state(self):
        """Renders a truthful empty state when no readable filesystem exists."""
        self.drive_combo.blockSignals(True)
        self.drive_combo.clear()
        self.drive_combo.setVisible(False)
        self.drive_combo.blockSignals(False)
        self.drive_name_lbl.setText(_("No storage devices detected"))
        self.drive_stats_lbl.setText("—")
        self.free_badge.setText("—")
        self.storage_bar.set_data([], 1)
        for row in self._category_rows.values():
            row.set_values(0, 0)
        while self.legend_layout.count():
            item = self.legend_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        while self.top_apps_layout.count():
            item = self.top_apps_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        tokens = get_theme_tokens(self.theme)
        empty = QLabel(_("No storage devices detected"))
        empty.setAlignment(Qt.AlignCenter)
        empty.setStyleSheet(
            f"font-size: 12px; color: {tokens['text_muted']}; padding: 16px; "
            "background: transparent; border: none;"
        )
        self.top_apps_layout.addWidget(empty)
        self._top_app_rows.clear()

    def _on_drive_changed(self, idx: int):
        if idx >= 0 and idx < len(self._drives):
            self._current_drive_idx = idx
            self.refresh_storage()

    def _populate_drive_header(self, drive: dict):
        total_str = format_bytes(drive["total"])
        used_str = format_bytes(drive["used"])
        free_str = format_bytes(drive["free"])
        pct = drive["percent"]

        self.drive_name_lbl.setText(f"{drive['label']} • {drive['fs_type']}")
        self.drive_stats_lbl.setText(f"{used_str} / {total_str} {_('Used').lower()} ({pct:.1f}%)")
        self.free_badge.setText(f"{free_str} {_('Free')}")

    def _on_scan_finished(self, data: dict):
        """Receives calculated deep category metrics and renders charts."""
        disk = data["disk"]
        cats = data["categories"]
        top_apps = data.get("top_apps", [])

        total = disk["total"]
        used = disk["used"]
        free = disk["free"]

        self._populate_drive_header({
            "label": self._drives[self._current_drive_idx]["label"] if self._drives else _("System Drive"),
            "fs_type": self._drives[self._current_drive_idx]["fs_type"] if self._drives else "ext4",
            "total": total,
            "used": used,
            "free": free,
            "percent": disk["percent"],
        })

        # Multi-segment capacity bar segments
        segments = [
            {"key": "apps", "label": _("Installed Applications"), "bytes": cats["apps"], "color": "#38bdf8"},
            {"key": "system", "label": _("System Files"), "bytes": cats["system"], "color": "#a855f7"},
            {"key": "docs", "label": _("Documents"), "bytes": cats["docs"], "color": "#10b981"},
            {"key": "pics", "label": _("Pictures"), "bytes": cats["pics"], "color": "#f59e0b"},
            {"key": "vids", "label": _("Videos"), "bytes": cats["vids"], "color": "#ec4899"},
            {"key": "mus", "label": _("Music"), "bytes": cats["mus"], "color": "#06b6d4"},
            {"key": "downloads", "label": _("Downloads"), "bytes": cats["downloads"], "color": "#f97316"},
            {"key": "cache", "label": _("Cache & Temporary"), "bytes": cats["cache"], "color": "#64748b"},
            {"key": "free", "label": _("Free Space"), "bytes": free, "color": "rgba(255, 255, 255, 0.12)"},
        ]
        self.storage_bar.set_data(segments, total)

        # Update category row meters
        for cat_key, row in self._category_rows.items():
            cat_bytes = cats.get(cat_key, 0)
            row.set_values(cat_bytes, used)

        # Populate Legend below the bar
        while self.legend_layout.count():
            item = self.legend_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        tokens = get_theme_tokens(self.theme)
        for idx, seg in enumerate(segments[:5]):
            pill = QWidget()
            pl = VitreLayout.horizontal(pill, spacing=6, margins=(0, 0, 0, 0))

            dot = QFrame()
            dot.setFixedSize(8, 8)
            dot.setStyleSheet(f"background-color: {seg['color']}; border-radius: 4px;")
            pl.addWidget(dot)

            txt = QLabel(f"{seg['label']} ({format_bytes(seg['bytes'])})")
            txt.setWordWrap(True)
            txt.setStyleSheet(f"font-size: 11px; color: {tokens['text_secondary']}; background: transparent; border: none;")
            pl.addWidget(txt)
            self.legend_layout.addWidget(pill, idx // 2, idx % 2)

        self.legend_layout.setColumnStretch(0, 1)
        self.legend_layout.setColumnStretch(1, 1)

        # Populate top apps card
        while self.top_apps_layout.count():
            item = self.top_apps_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._top_app_rows.clear()

        if top_apps:
            for idx, app in enumerate(top_apps):
                if idx > 0:
                    sep = QFrame()
                    sep.setFrameShape(QFrame.HLine)
                    sep.setStyleSheet(f"background: {tokens['separator']}; max-height: 1px; margin: 2px 0; border: none;")
                    self.top_apps_layout.addWidget(sep)

                row = TopAppRowWidget(
                    app_id=app["id"],
                    name=app["name"],
                    icon_name=app["icon"],
                    category=app["category"],
                    size_bytes=app["size_bytes"],
                    theme=self.theme
                )
                row.clicked.connect(self.navigate_to_app.emit)
                self.top_apps_layout.addWidget(row)
                self._top_app_rows.append(row)
        else:
            no_apps = QLabel(_("No applications found"))
            no_apps.setAlignment(Qt.AlignCenter)
            no_apps.setStyleSheet(f"font-size: 12px; color: {tokens['text_muted']}; padding: 16px; background: transparent; border: none;")
            self.top_apps_layout.addWidget(no_apps)

    # -----------------------------------------------------------------------
    # Actions
    # -----------------------------------------------------------------------
    def _action_clear_temp_cache(self):
        """Prompts confirmation and clears user cache (~/.cache) and temporary files."""
        def _do_clear():
            home = Path.home()
            cache_dir = home / ".cache"
            cleared_bytes = 0

            if cache_dir.exists():
                try:
                    for item in cache_dir.iterdir():
                        try:
                            if item.is_file():
                                cleared_bytes += item.stat().st_size
                                item.unlink(missing_ok=True)
                            elif item.is_dir():
                                cleared_bytes += shutil.disk_usage(str(item)).used
                                shutil.rmtree(item, ignore_errors=True)
                        except Exception:
                            pass
                except Exception:
                    pass

            VitreAlert.information(
                parent=self,
                title=_("Storage"),
                message=_("Temporary files cleared successfully."),
                theme=self.theme
            )
            self.refresh_storage()

        alert = VitreAlert.question(
            parent=self,
            title=_("Clear Temporary Files"),
            message=_("Are you sure you want to clear temporary files and application cache?"),
            theme=self.theme
        )
        alert.accepted.connect(_do_clear)

    # -----------------------------------------------------------------------
    # Theme & i18n
    # -----------------------------------------------------------------------
    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)

        self.page_title.setStyleSheet(f"font-size: 20px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        self.page_sub.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        self.cat_header_lbl.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        self.top_apps_header.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        self.maint_header.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")

        self.btn_refresh.setIcon(SvgIconHelper.fixed_icon("refresh", tokens['text_main'], 13))
        self.btn_refresh.setStyleSheet(f"""
            QPushButton {{
                background: {tokens['btn_bg']};
                border: 1px solid {tokens['btn_border']};
                border-radius: 8px;
                padding: 0 14px;
                font-size: 12px;
                font-weight: 600;
                color: {tokens['text_main']};
            }}
            QPushButton:hover {{
                background: {tokens['btn_hover_bg']};
            }}
        """)

        self.drive_card.update_theme(self.theme)
        self.cat_card.update_theme(self.theme)
        self.top_apps_card.update_theme(self.theme)
        self.maint_card.update_theme(self.theme)
        self.storage_bar.update_theme(self.theme)

        for row in self._category_rows.values():
            row.update_theme(self.theme)
        for app_row in self._top_app_rows:
            app_row.update_theme(self.theme)

    def retranslate_ui(self):
        self.page_title.setText(_("Storage"))
        self.page_sub.setText(_("Manage disk space, installed applications, and file categories"))
        self.btn_refresh.setText(f" {_('Refresh')}")
        self.cat_header_lbl.setText(_("Storage Breakdown"))
        self.top_apps_header.setText(_("Top Space-Consuming Applications"))
        self.btn_all_apps.setText(f"{_('Manage')} →")
        self.maint_header.setText(_("Storage Maintenance"))
        self.btn_clean_all.setText(_("Clear"))
        self.btn_maint_apps.setText(_("Manage"))
        self.row_maint_clean.set_title(_("Clear Temporary Files"))
        self.row_maint_clean.set_description(_("Free up storage by clearing application caches, logs, and temp files"))
        self.row_maint_apps.set_title(_("Installed Applications"))
        self.row_maint_apps.set_description(_("View all installed packages, disable background services, or uninstall software"))

        titles = {
            "apps": _("Installed Applications"),
            "system": _("System Files"),
            "docs": _("Documents"),
            "pics": _("Pictures"),
            "vids": _("Videos"),
            "mus": _("Music"),
            "downloads": _("Downloads"),
            "cache": _("Cache & Temporary"),
        }
        for k, title in titles.items():
            if k in self._category_rows:
                self._category_rows[k].title_lbl.setText(title)

    def closeEvent(self, event):
        if self._worker and self._worker.isRunning():
            self._worker.abort()
            self._worker.wait(100)
        try:
            vl_unsubscribe(self.retranslate_ui)
        except Exception:
            pass
        super().closeEvent(event)
