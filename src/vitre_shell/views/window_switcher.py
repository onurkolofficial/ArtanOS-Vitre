"""
Vitre Shell Alt+Tab Window Switcher (Pencere Değiştirici)
Provides a full-screen frosted glass blur overlay with live window previews,
MRU (Most Recently Used) navigation, and an empty state when no windows are open.
"""

from typing import List, Optional
from PySide6.QtCore import (
    Qt, Signal, Property, QPropertyAnimation, QEasingCurve, QTimer
)
from PySide6.QtGui import (
    QPainter, QColor, QCursor, QLinearGradient, QPixmap, QImage
)
from PySide6.QtWidgets import (
    QWidget, QFrame, QLabel, QPushButton, QHBoxLayout,
    QVBoxLayout, QScrollArea, QGraphicsDropShadowEffect
)

from src.vitre_shell.core.blur import SharedBlurProvider, _get_tiled_noise_pixmap
from src.vitre_shell.components.dock import (
    THUMB_RETRY_DELAYS_MS, thumbnail_loader, _preview_pixmap, _fit_thumbnail
)
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.i18n import _
from src.vitre_shell.window_manager.container import VitreWindowContainer


class AltTabCardWidget(QFrame):
    """
    Card representing a single open window container in the Alt+Tab switcher.
    Shows app icon, window title, optional workspace badge, live thumbnail preview,
    and a quick close button.
    """
    clicked = Signal(object)
    close_requested = Signal(object)

    def __init__(self, container: VitreWindowContainer, theme, current_workspace: int, parent=None, grab_live: bool = True):
        super().__init__(parent)
        self.container = container
        self.theme = theme
        self.current_workspace = current_workspace
        self._is_selected = False
        self._thumb_done = False
        self._retries = 0
        self._win_id = str(getattr(container, "win_id", "") or "")
        self.setObjectName("altTabCard")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setFixedWidth(236)
        self.setFixedHeight(180)
        self._connected_loader = False
        if self._win_id:
            try:
                thumbnail_loader().loaded.connect(self._on_thumbnail)
                self._connected_loader = True
            except Exception:
                pass

        self._build_ui(grab_live=grab_live)
        self.set_selected(False)

    def cleanup(self):
        """Disconnects loader signals and cancels any pending retry timers."""
        self._thumb_done = True
        if getattr(self, "_connected_loader", False):
            try:
                thumbnail_loader().loaded.disconnect(self._on_thumbnail)
            except Exception:
                pass
            self._connected_loader = False

    def refresh_thumbnail(self, grab_live: bool = True):
        """Re-renders the thumbnail (used for deferred live grabs)."""
        try:
            if self._thumb_done:
                return
            if self._win_id:
                # Top-level window: ask the compositor on a worker thread.
                thumbnail_loader().request(self._win_id, 216, 126)
                self._retry_thumbnail()
                return
            self._load_thumbnail(grab_live=grab_live)
            if not self._thumb_done:
                self._retry_thumbnail()
        except RuntimeError:
            pass
        except Exception:
            pass

    def _retry_thumbnail(self):
        """Second chance for a window whose first buffer is not ready yet."""
        if self._thumb_done or self._retries >= len(THUMB_RETRY_DELAYS_MS):
            return
        try:
            QTimer.singleShot(THUMB_RETRY_DELAYS_MS[self._retries], self, self.refresh_thumbnail)
            self._retries += 1
        except Exception:
            pass

    def _on_thumbnail(self, win_id, pixmap):
        try:
            if not self.isVisible() and not self.parent():
                return
        except RuntimeError:
            return
        try:
            if str(win_id) != self._win_id or self._thumb_done or pixmap is None:
                return
            if isinstance(pixmap, QImage):
                pixmap = QPixmap.fromImage(pixmap)
            if not isinstance(pixmap, QPixmap) or pixmap.isNull():
                return
            cropped = _fit_thumbnail(pixmap, 216, 126)
            if cropped is not None and not cropped.isNull():
                self.thumb_lbl.setPixmap(cropped)
                self._thumb_done = True
                try:
                    self.container._cached_preview_pixmap = pixmap
                except Exception:
                    pass
        except Exception:
            pass

    def _build_ui(self, grab_live: bool = True):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 10)
        lay.setSpacing(6)

        # 1. Header: Mini App Icon + Window Title + (Optional Workspace Pill) + Close Button
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(6)

        icon_name = (
            getattr(self.container, "icon_name", "")
            or getattr(self.container, "app_id", "app")
        )
        self.mini_icon = QLabel(self)
        self.mini_icon.setFixedSize(16, 16)
        try:
            self.mini_icon.setPixmap(SvgIconHelper.icon(icon_name, "#38bdf8", 16).pixmap(16, 16))
        except Exception:
            pass
        header.addWidget(self.mini_icon)

        title_text = (
            getattr(self.container, "title", None)
            or self.container.windowTitle()
            or getattr(self.container, "app_id", "Window")
        )
        self.title_lbl = QLabel(title_text, self)
        self.title_lbl.setObjectName("cardTitle")
        self.title_lbl.setStyleSheet("font-size: 11px; font-weight: 600;")
        fm = self.title_lbl.fontMetrics()
        self.title_lbl.setText(fm.elidedText(title_text, Qt.ElideRight, 110))
        header.addWidget(self.title_lbl, 1)

        win_ws = getattr(self.container, "workspace", 0)
        if win_ws != self.current_workspace:
            ws_badge = QLabel(f"W{win_ws + 1}", self)
            ws_badge.setStyleSheet("""
                background: rgba(56, 189, 248, 0.2);
                color: #38bdf8;
                border: 1px solid rgba(56, 189, 248, 0.4);
                border-radius: 4px;
                font-size: 9px;
                font-weight: bold;
                padding: 1px 4px;
            """)
            ws_badge.setToolTip(_("Workspace {num}").format(num=win_ws + 1))
            header.addWidget(ws_badge)

        self.close_btn = QPushButton("✕", self)
        self.close_btn.setFixedSize(18, 18)
        self.close_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.close_btn.setToolTip(_("Close Window"))
        self.close_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                color: #94a3b8;
                border: none;
                border-radius: 9px;
                font-size: 10px;
                font-weight: bold;
                padding: 0px;
            }
            QPushButton:hover {
                background: #ef4444;
                color: #ffffff;
            }
        """)
        self.close_btn.clicked.connect(self._on_close_clicked)
        header.addWidget(self.close_btn)

        lay.addLayout(header)

        # 2. Thumbnail Preview Frame
        self.thumb_lbl = QLabel(self)
        self.thumb_lbl.setFixedSize(216, 126)
        self.thumb_lbl.setAlignment(Qt.AlignCenter)
        self.thumb_lbl.setStyleSheet("""
            background: rgba(0, 0, 0, 0.35);
            border-radius: 8px;
            border: 1px solid rgba(255, 255, 255, 0.06);
        """)

        self._load_thumbnail(grab_live=grab_live)
        lay.addWidget(self.thumb_lbl, 0, Qt.AlignCenter)
    def _load_thumbnail(self, grab_live: bool = True):
        """Loads an embedded window's preview.

        grab() tam pencereyi ana thread'de yakalar — Alt+Tab açılışında
        her karta uygulamak donma yapar. Önce önbellek, yoksa canlı.
        Top-level pencereler bu yoldan geçmez: onlar kompozitörden
        ThumbnailLoader ile, ayrı bir iş parçacığında istenir.
        """
        try:
            if self._win_id:
                # Top-level window: check if a cached preview is already available
                cached = getattr(self.container, "_cached_preview_pixmap", None)
                if cached is not None:
                    if isinstance(cached, QImage):
                        cached = QPixmap.fromImage(cached)
                    if isinstance(cached, QPixmap) and not cached.isNull():
                        cropped = _fit_thumbnail(cached, 216, 126)
                        if cropped is not None and not cropped.isNull():
                            self.thumb_lbl.setPixmap(cropped)
                            self._thumb_done = True
                            return
                # Otherwise, show app icon placeholder while thumbnail_loader fetches fresh frame
                icon_name = getattr(self.container, "icon_name", "app") or "app"
                fallback_icon = SvgIconHelper.icon(icon_name, "#38bdf8", 44)
                self.thumb_lbl.setPixmap(fallback_icon.pixmap(44, 44))
                self._thumb_done = False
                return

            pixmap = getattr(self.container, "_cached_preview_pixmap", None)
            if (pixmap is None or (hasattr(pixmap, "isNull") and pixmap.isNull())) and grab_live:
                pixmap = _preview_pixmap(self.container)

            if isinstance(pixmap, QImage):
                pixmap = QPixmap.fromImage(pixmap)

            cropped = _fit_thumbnail(pixmap, 216, 126)
            if cropped is not None and not cropped.isNull():
                self.thumb_lbl.setPixmap(cropped)
                self._thumb_done = True
            else:
                # Stylized placeholder fallback
                icon_name = getattr(self.container, "icon_name", "app") or "app"
                fallback_icon = SvgIconHelper.icon(icon_name, "#38bdf8", 44)
                self.thumb_lbl.setPixmap(fallback_icon.pixmap(44, 44))
                self._thumb_done = False
        except Exception:
            pass

    def set_selected(self, selected: bool):
        self._is_selected = selected
        if selected:
            self.setStyleSheet("""
                #altTabCard {
                    background: rgba(56, 189, 248, 0.16);
                    border: 2px solid #38bdf8;
                    border-radius: 12px;
                }
                #cardTitle {
                    color: #ffffff;
                }
            """)
        else:
            self.setStyleSheet("""
                #altTabCard {
                    background: rgba(255, 255, 255, 0.05);
                    border: 1px solid rgba(255, 255, 255, 0.09);
                    border-radius: 12px;
                }
                #cardTitle {
                    color: #cbd5e1;
                }
            """)

    def _on_close_clicked(self):
        self.close_requested.emit(self.container)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.container)
            event.accept()
            return
        super().mousePressEvent(event)

    def enterEvent(self, event):
        if not self._is_selected:
            self.setStyleSheet("""
                #altTabCard {
                    background: rgba(255, 255, 255, 0.10);
                    border: 1px solid rgba(56, 189, 248, 0.5);
                    border-radius: 12px;
                }
                #cardTitle {
                    color: #ffffff;
                }
            """)
        super().enterEvent(event)

    def leaveEvent(self, event):
        if not self._is_selected:
            self.set_selected(False)
        super().leaveEvent(event)


class AltTabEmptyStateWidget(QFrame):
    """
    Elegantly displayed centered message when no applications are open:
    'Aktif bir işlem yok'
    """
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("emptyStateCard")
        self.setFixedWidth(380)
        self.setFixedHeight(190)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 24, 24, 24)
        lay.setSpacing(10)
        lay.setAlignment(Qt.AlignCenter)

        # 1. Large glowing icon
        icon_lbl = QLabel(self)
        icon_lbl.setAlignment(Qt.AlignCenter)
        try:
            icon_lbl.setPixmap(SvgIconHelper.icon("layers", "#38bdf8", 48).pixmap(48, 48))
        except Exception:
            icon_lbl.setText("📁")
            icon_lbl.setStyleSheet("font-size: 36px;")
        lay.addWidget(icon_lbl)

        # 2. Main title: "Aktif bir işlem yok"
        title_lbl = QLabel(_("No active tasks"), self)
        title_lbl.setObjectName("emptyTitle")
        title_lbl.setAlignment(Qt.AlignCenter)
        title_lbl.setStyleSheet("color: #f8fafc; font-size: 16px; font-weight: bold;")
        lay.addWidget(title_lbl)

        # 3. Subtitle / Hint
        sub_lbl = QLabel(_("No open windows or background applications"), self)
        sub_lbl.setObjectName("emptySub")
        sub_lbl.setAlignment(Qt.AlignCenter)
        sub_lbl.setWordWrap(True)
        sub_lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")
        lay.addWidget(sub_lbl)

        self.setStyleSheet("""
            #emptyStateCard {
                background: rgba(15, 23, 42, 0.65);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 16px;
            }
        """)


class AltTabSwitcherOverlay(QWidget):
    """
    Full-screen blurred desktop overlay for Alt+Tab window switching.
    Presents open applications ordered by MRU (Most Recently Used).
    If no apps are open, presents an 'Aktif bir işlem yok' empty state card.
    """
    switcher_closed = Signal()

    def __init__(self, theme, window_manager, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.window_manager = window_manager
        self.setObjectName("altTabSwitcherOverlay")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.StrongFocus)

        self._blur_opacity: float = 0.0
        self._anim: Optional[QPropertyAnimation] = None

        self._windows: List[VitreWindowContainer] = []
        self._cards: List[AltTabCardWidget] = []
        self._selected_index: int = 0

        self._build_ui()
        self.hide()

    def get_blur_opacity(self) -> float:
        return self._blur_opacity

    def set_blur_opacity(self, val: float):
        self._blur_opacity = max(0.0, min(1.0, float(val)))
        self.update()

    blur_opacity = Property(float, get_blur_opacity, set_blur_opacity)

    def _build_ui(self):
        main_lay = QVBoxLayout(self)
        main_lay.setContentsMargins(20, 20, 20, 20)
        main_lay.setAlignment(Qt.AlignCenter)

        # Floating center container
        self._container = QFrame(self)
        self._container.setObjectName("altTabContainer")
        self._container.setStyleSheet("""
            #altTabContainer {
                background: rgba(15, 23, 42, 0.82);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 20px;
            }
        """)

        # Drop shadow effect
        shadow = QGraphicsDropShadowEffect(self._container)
        shadow.setBlurRadius(42)
        shadow.setColor(QColor(0, 0, 0, 160))
        shadow.setOffset(0, 10)
        self._container.setGraphicsEffect(shadow)

        self.container_layout = QVBoxLayout(self._container)
        self.container_layout.setContentsMargins(20, 16, 20, 16)
        self.container_layout.setSpacing(12)

        # Header bar: Title + Shortcut Helper Hint
        self.header_bar = QHBoxLayout()
        self.header_bar.setContentsMargins(4, 0, 4, 0)

        self.header_title = QLabel(_("Switch Windows"), self._container)
        self.header_title.setStyleSheet("color: #f1f5f9; font-size: 13px; font-weight: 700; letter-spacing: 0.5px;")
        self.header_bar.addWidget(self.header_title)
        self.header_bar.addStretch()

        self.shortcut_hint = QLabel("Alt+Tab • ⇄ Ok Tuşları • Bırak: Aç", self._container)
        self.shortcut_hint.setStyleSheet("color: #64748b; font-size: 11px;")
        self.header_bar.addWidget(self.shortcut_hint)

        self.container_layout.addLayout(self.header_bar)

        # Scroll Area for window preview cards
        self.scroll_area = QScrollArea(self._container)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet("""
            QScrollArea {
                background: transparent;
                border: none;
            }
            QScrollBar:horizontal {
                background: rgba(255, 255, 255, 0.05);
                height: 6px;
                border-radius: 3px;
                margin: 0px;
            }
            QScrollBar::handle:horizontal {
                background: rgba(255, 255, 255, 0.2);
                border-radius: 3px;
                min-width: 24px;
            }
            QScrollBar::handle:horizontal:hover {
                background: #38bdf8;
            }
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
                width: 0px;
            }
        """)

        self.scroll_content = QWidget()
        self.scroll_content.setStyleSheet("background: transparent;")
        self.cards_layout = QHBoxLayout(self.scroll_content)
        self.cards_layout.setContentsMargins(4, 4, 4, 4)
        self.cards_layout.setSpacing(12)
        self.cards_layout.setAlignment(Qt.AlignCenter)
        self.scroll_area.setWidget(self.scroll_content)

        self.container_layout.addWidget(self.scroll_area)

        # Footer bar: Selected Window Info
        self.footer_lbl = QLabel(self._container)
        self.footer_lbl.setAlignment(Qt.AlignCenter)
        self.footer_lbl.setStyleSheet("color: #94a3b8; font-size: 11px; font-weight: 500;")
        self.container_layout.addWidget(self.footer_lbl)

        main_lay.addWidget(self._container, 0, Qt.AlignCenter)

    def show_switcher(self, reverse: bool = False):
        """
        Activates the switcher overlay. Populates cards with open windows in MRU order.
        If no windows are open, displays the 'Aktif bir işlem yok' card.
        """
        desktop = self.parentWidget() or self.window()
        if desktop and hasattr(desktop, "rect"):
            self.setGeometry(desktop.rect())

        # Grab windows in MRU order from window manager
        if hasattr(self.window_manager, "get_mru_windows"):
            self._windows = list(self.window_manager.get_mru_windows())
        else:
            self._windows = list(getattr(self.window_manager, "containers", []))

        # Query external system applications (running via Arvit Wayland or X11)
        try:
            from src.vitre_shell.services.external_windows import external_windows_service
            ext_wins = external_windows_service.get_windows()
            if ext_wins:
                self._windows.extend(ext_wins)
        except Exception:
            pass

        # Clear existing cards and content
        self._clear_cards()

        current_ws = getattr(self.window_manager, "active_workspace", 0)

        if self._windows:
            self.header_title.setText(_("Switch Windows"))
            self.shortcut_hint.show()
            self.scroll_area.show()
            self.footer_lbl.show()

            # Faz 0: açılışı bloklamamak için önce önbellek/yer tutucu;
            # canlı grab seçili karta + kuyruğa bölünür.
            for win in self._windows:
                card = AltTabCardWidget(win, self.theme, current_ws, self.scroll_content, grab_live=False)
                card.clicked.connect(self._on_card_clicked)
                card.close_requested.connect(self._on_card_close_requested)
                self._cards.append(card)
                self.cards_layout.addWidget(card)

            # Determine initial index
            # Standard OS behavior: when Alt+Tab is pressed, focus shifts to the 2nd MRU window (index 1).
            # If reverse (Alt+Shift+Tab), focus shifts to the last MRU window.
            if len(self._windows) > 1:
                if reverse:
                    self._selected_index = len(self._windows) - 1
                else:
                    self._selected_index = 1
            else:
                self._selected_index = 0

            self._update_selection()
            self._update_container_geometry()
            # Seçili kartın canlı önizlemesi hemen, kalanlar olay döngüsüne yayılır.
            try:
                if 0 <= self._selected_index < len(self._cards):
                    self._cards[self._selected_index].refresh_thumbnail(grab_live=True)
                rest = [c for i, c in enumerate(self._cards) if i != self._selected_index]
                if rest:
                    def _fill_rest(cards=rest, idx=0):
                        try:
                            if not self.isVisible():
                                return
                            if idx < len(cards):
                                cards[idx].refresh_thumbnail(grab_live=True)
                        except Exception:
                            pass
                        if idx + 1 < len(cards) and self.isVisible():
                            QTimer.singleShot(16, self, lambda: _fill_rest(cards, idx + 1))
                    QTimer.singleShot(32, self, lambda: _fill_rest())
            except Exception:
                pass
        else:
            # 0 windows: Empty state
            self.header_title.setText(_("No active tasks"))
            self.shortcut_hint.hide()
            self.footer_lbl.hide()

            empty_widget = AltTabEmptyStateWidget(self.theme, self.scroll_content)
            self.cards_layout.addWidget(empty_widget)
            self.scroll_area.show()

            self._selected_index = -1
            self._container.setFixedSize(440, 260)

        self.raise_()
        self.fade_in(150)
        self.setFocus()
        self.activateWindow()
        # The switcher lives inside the shell's desktop surface, which the
        # compositor stacks *under* the application windows: without asking
        # for the shell to be raised, the menu opens behind them.
        try:
            from src.vitre_shell.services.external_windows import OVERLAY_MENU
            self.parentWidget().push_shell_overlay("alt-tab", OVERLAY_MENU)
        except Exception:
            pass

    def hideEvent(self, event):
        # Leaving the overlay restores the applications the compositor hid.
        try:
            self.parentWidget().release_shell_overlay("alt-tab")
        except Exception:
            pass
        super().hideEvent(event)

    def _clear_cards(self):
        for c in self._cards:
            try:
                c.cleanup()
            except Exception:
                pass
            c.hide()
            c.setParent(None)
            c.deleteLater()
        self._cards.clear()

        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            w = item.widget()
            if w:
                if hasattr(w, "cleanup"):
                    try:
                        w.cleanup()
                    except Exception:
                        pass
                w.hide()
                w.setParent(None)
                w.deleteLater()

    def _update_container_geometry(self):
        num_cards = len(self._cards)
        card_w = 236
        spacing = 12
        padding = 48
        needed_w = padding + num_cards * card_w + max(0, num_cards - 1) * spacing

        desktop_w = self.width() if self.width() > 0 else 1280
        max_allowed_w = int(desktop_w * 0.88)
        container_w = max(420, min(needed_w, max_allowed_w))
        container_h = 280

        self._container.setFixedSize(container_w, container_h)

    def _update_selection(self):
        if not self._windows or self._selected_index < 0:
            return

        self._selected_index = max(0, min(self._selected_index, len(self._windows) - 1))

        for idx, card in enumerate(self._cards):
            card.set_selected(idx == self._selected_index)

        # Update footer text
        current_win = self._windows[self._selected_index]
        win_title = getattr(current_win, "title", "") or current_win.windowTitle() or getattr(current_win, "app_id", "")
        ws_num = getattr(current_win, "workspace", 0) + 1
        self.footer_lbl.setText(f"{win_title}  •  {_('Workspace {num}').format(num=ws_num)}")

        # Ensure selected card is scrolled into view
        if 0 <= self._selected_index < len(self._cards):
            selected_card = self._cards[self._selected_index]
            self.scroll_area.ensureWidgetVisible(selected_card, 20, 0)

    def cycle_next(self):
        """Advances selection to the next window."""
        if not self._windows:
            return
        self._selected_index = (self._selected_index + 1) % len(self._windows)
        self._update_selection()

    def cycle_prev(self):
        """Moves selection to the previous window."""
        if not self._windows:
            return
        self._selected_index = (self._selected_index - 1) % len(self._windows)
        self._update_selection()

    def commit_selection(self):
        """Activates the selected window and closes the switcher."""
        target = None
        if self._windows and 0 <= self._selected_index < len(self._windows):
            target = self._windows[self._selected_index]
            target_ws = getattr(target, "workspace", 0)

            # Switch workspace if window resides in another workspace.
            # The compositor is authoritative, so compare against its value.
            from src.vitre_shell.services.workspace_service import workspace_service
            current_ws = workspace_service.active()
            if current_ws is None and hasattr(self.window_manager, "active_workspace"):
                current_ws = self.window_manager.active_workspace
            if current_ws is not None and target_ws != current_ws:
                if hasattr(self.window_manager, "set_workspace"):
                    self.window_manager.set_workspace(target_ws)
                else:
                    workspace_service.set_active(target_ws)

            # Restore and activate window
            from src.vitre_shell.services.external_windows import ExternalWindowItem
            if isinstance(target, ExternalWindowItem):
                target.activate()
            elif hasattr(self.window_manager, "activate_window"):
                self.window_manager.activate_window(target)
            elif hasattr(target, "activate"):
                target.activate()

        # Re-assert focus after the overlay fades out so hiding it
        # cannot pull keyboard focus away from the target window.
        self.fade_out(120, callback=lambda: self._refocus_target(target))

    def _refocus_target(self, target):
        """Ensures keyboard focus lands inside the committed window."""
        try:
            if target is None:
                return
            from src.vitre_shell.services.external_windows import ExternalWindowItem
            if isinstance(target, ExternalWindowItem):
                target.activate()
                return
            if hasattr(target, "isVisible") and (not target.isVisible() or target.isHidden()):
                return
            if hasattr(target, "_focus_content"):
                target._focus_content()
            elif hasattr(self.window_manager, "activate_window"):
                self.window_manager.activate_window(target)
        except Exception:
            pass

    def cancel(self):
        """Dismisses the switcher without changing active window focus."""
        self.fade_out(120)

    def _on_card_clicked(self, container):
        """Immediately activates clicked window and closes switcher."""
        if container in self._windows:
            self._selected_index = self._windows.index(container)
            self.commit_selection()

    def _on_card_close_requested(self, container):
        """Closes the specified window and refreshes the card list."""
        if hasattr(container, "close_window"):
            container.close_window()
        elif hasattr(container, "close"):
            container.close()

        # Ensure container is removed from window manager if not already done via signal
        if hasattr(self.window_manager, "_on_window_closed") and container in getattr(self.window_manager, "containers", []):
            self.window_manager._on_window_closed(container)

        if container in self._windows:
            idx = self._windows.index(container)
            self._windows.remove(container)
            if idx < len(self._cards):
                card = self._cards.pop(idx)
                try:
                    card.cleanup()
                except Exception:
                    pass
                card.hide()
                card.setParent(None)
                card.deleteLater()

        if not self._windows:
            # Switch to empty state
            self.header_title.setText(_("No active tasks"))
            self.shortcut_hint.hide()
            self.footer_lbl.hide()
            self._clear_cards()
            empty_widget = AltTabEmptyStateWidget(self.theme, self.scroll_content)
            self.cards_layout.addWidget(empty_widget)
            self._selected_index = -1
            self._container.setFixedSize(440, 260)
        else:
            self._selected_index = min(self._selected_index, len(self._windows) - 1)
            self._update_selection()
            self._update_container_geometry()

    def fade_in(self, duration: int = 150):
        if self._anim:
            self._anim.stop()
        if not self.isVisible():
            self._blur_opacity = 0.0
            self.show()
        self._anim = QPropertyAnimation(self, b"blur_opacity", self)
        self._anim.setDuration(duration)
        self._anim.setStartValue(self._blur_opacity)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.start()

    def fade_out(self, duration: int = 120, callback=None):
        if not self.isVisible() and self._blur_opacity <= 0.0:
            if callback:
                callback()
            self.switcher_closed.emit()
            return
        if self._anim:
            self._anim.stop()
        self._anim = QPropertyAnimation(self, b"blur_opacity", self)
        self._anim.setDuration(duration)
        self._anim.setStartValue(self._blur_opacity)
        self._anim.setEndValue(0.0)
        self._anim.setEasingCurve(QEasingCurve.Type.InCubic)

        def _on_finish():
            self.hide()
            self._blur_opacity = 0.0
            self.switcher_closed.emit()
            if callback:
                callback()

        self._anim.finished.connect(_on_finish)
        self._anim.start()

    def paintEvent(self, event):
        """Paints full-screen wallpaper blur and acrylic noise tint."""
        if self._blur_opacity <= 0.001 or self.width() <= 0 or self.height() <= 0:
            return

        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setOpacity(self._blur_opacity)

        desktop = self.parentWidget() or self.window()
        blurred = None
        if desktop and hasattr(desktop, "blurred_wallpaper") and desktop.blurred_wallpaper:
            blurred = desktop.blurred_wallpaper
        if blurred is None or blurred.isNull():
            blurred = SharedBlurProvider.get_blurred_pixmap()

        # 1. Background Blur Wallpaper (aspect-cover + center-crop: duvar
        # kağıdıyla birebir hizalı; düz stretch sola kayma yapıyordu)
        if blurred and not blurred.isNull() and blurred.width() > 0 and blurred.height() > 0:
            if blurred.size() != self.size():
                _cover = blurred.scaled(self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                if not _cover.isNull() and _cover.width() >= self.width() and _cover.height() >= self.height():
                    _cx = max(0, (_cover.width() - self.width()) // 2)
                    _cy = max(0, (_cover.height() - self.height()) // 2)
                    _crop = _cover.copy(_cx, _cy, self.width(), self.height())
                    p.drawPixmap(0, 0, _crop if not _crop.isNull() else _cover)
                else:
                    p.drawPixmap(0, 0, _cover if not _cover.isNull() else blurred)
            else:
                p.drawPixmap(0, 0, blurred)
        else:
            # Fallback dark gradient
            grad = QLinearGradient(0, 0, 0, self.height())
            grad.setColorAt(0.0, QColor(15, 23, 42, 240))
            grad.setColorAt(1.0, QColor(3, 7, 18, 250))
            p.fillRect(self.rect(), grad)

        # 2. Acrylic noise grain (Faz 0: önbellekli tek çizim, aynı pikseller)
        noise_pm = _get_tiled_noise_pixmap(self.width(), self.height())
        if noise_pm and not noise_pm.isNull() and noise_pm.width() > 0:
            old_op = p.compositionMode()
            p.setCompositionMode(QPainter.CompositionMode_Overlay)
            p.drawPixmap(self.rect(), noise_pm)
            p.setCompositionMode(old_op)

        # 3. Translucent deep glass tint
        tint = QColor(10, 15, 26, int(185 * self._blur_opacity))
        p.fillRect(self.rect(), tint)

    def mousePressEvent(self, event):
        """Clicking on empty blurred area cancels the switcher."""
        if not self._container.geometry().contains(event.pos()):
            self.cancel()
            event.accept()
            return
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        key = event.key()
        modifiers = event.modifiers()

        if key in (Qt.Key_Tab, Qt.Key_Backtab):
            if modifiers & Qt.ShiftModifier or key == Qt.Key_Backtab:
                self.cycle_prev()
            else:
                self.cycle_next()
            event.accept()
            return

        if key in (Qt.Key_Left, Qt.Key_Up):
            self.cycle_prev()
            event.accept()
            return

        if key in (Qt.Key_Right, Qt.Key_Down):
            self.cycle_next()
            event.accept()
            return

        if key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.commit_selection()
            event.accept()
            return

        if key == Qt.Key_Escape:
            self.cancel()
            event.accept()
            return

        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        """Commits selection only when the Alt, Ctrl, or Meta modifier key is released."""
        key = event.key()
        released_mod = key in (
            Qt.Key.Key_Alt, Qt.Key.Key_AltGr,
            Qt.Key.Key_Control, Qt.Key.Key_Meta
        )
        if released_mod:
            self.commit_selection()
            event.accept()
            return
        super().keyReleaseEvent(event)
