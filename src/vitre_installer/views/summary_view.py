# -*- coding: utf-8 -*-
"""
Step 7 View: Pre-Installation Summary & Real-Time Installation Progress View
Built 100% with Vitre UI components (VitreViewStack, VitreCard, VitreLayout.horizontal / vertical,
VitreIcon, VitreText, VitreProgressBar, VitreLogView).
"""

from typing import List, Optional, Tuple
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreCard,
    VitreLayout,
    VitreViewStack,
    VitreIcon,
    VitreText,
    VitreProgressBar,
    VitreLogView,
)
from src.vitre_diskman.core.models import format_bytes
from src.vitre_installer.core.models import InstallConfig
from src.vitre_installer.core.engine import InstallationWorker


class SummaryInstallStep(QWidget):
    """
    Step 7: Displays summary review cards before installation, and switches to
    the real-time installation progress bar + phase tracker + terminal log when
    the user clicks 'Install Now'.
    """
    install_started = Signal()
    install_succeeded = Signal(str)
    install_failed = Signal(str)

    def __init__(self, config: InstallConfig, simulate: bool = False, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.cfg = config
        self.simulate = simulate
        self.worker: Optional[InstallationWorker] = None
        self._is_installing = False
        self._phase_labels: List[VitreText] = []
        self._init_ui()

    def _init_ui(self):
        root = VitreLayout.vertical(self, spacing=10, margins=(24, 14, 24, 10))

        self.stack = VitreViewStack(self, id="installer_summary_stack")
        self._init_review_page()
        self._init_progress_page()
        root.add_widget(self.stack, 1)

    def _init_review_page(self):
        page = QWidget(self.stack)
        lay = VitreLayout.vertical(page, spacing=10, margins=0)

        # Warning Card (VitreCard variant="warning")
        warn_card = VitreCard(
            parent=page,
            variant="warning",
            orientation="horizontal",
            padding=(14, 10, 14, 10),
            spacing=10,
            id="installer_warn_card",
        )
        warn_card.add_widget(VitreIcon(icon="alert", size=20, variant="warning", parent=warn_card))

        self.warn_lbl = VitreText(
            _("Review your installation settings carefully. Clicking 'Install Now' will format the selected target partitions and install ArtanOS."),
            size="caption",
            weight="medium",
            variant="warning",
            wrap=True,
            parent=warn_card,
        )
        warn_card.add_widget(self.warn_lbl, 1)
        lay.add_widget(warn_card, 0)

        # 2x2 Summary Cards Grid
        row1 = VitreLayout.horizontal(spacing=12)
        self.card_locale, self.title_locale, self.body_locale = self._create_summary_card("globe", _("Language & Keyboard"))
        self.card_tz, self.title_tz, self.body_tz = self._create_summary_card("clock", _("Timezone & Region"))
        row1.add_widget(self.card_locale, 1)
        row1.add_widget(self.card_tz, 1)
        lay.add_layout(row1, 1)

        row2 = VitreLayout.horizontal(spacing=12)
        self.card_disk, self.title_disk, self.body_disk = self._create_summary_card("harddrive", _("Disk, File System & GRUB2"))
        self.card_user, self.title_user, self.body_user = self._create_summary_card("user", _("User Account & Hostname"))
        row2.add_widget(self.card_disk, 1)
        row2.add_widget(self.card_user, 1)
        lay.add_layout(row2, 1)

        self.stack.add_page(page)

    def _create_summary_card(self, icon_name: str, title: str):
        card = VitreCard(
            parent=self,
            orientation="vertical",
            padding=(14, 12, 14, 12),
            spacing=6,
        )
        hdr = VitreLayout.horizontal(spacing=8)
        hdr.add_widget(VitreIcon(icon=icon_name, size=18, variant="accent", parent=card))
        t_lbl = VitreText(title, size="body", weight="bold", variant="accent", parent=card)
        hdr.add_widget(t_lbl, 1)
        card.add_layout(hdr)

        b_lbl = VitreText("", size="caption", variant="primary", align="top", wrap=True, parent=card)
        card.add_widget(b_lbl, 1)
        return card, t_lbl, b_lbl

    def _init_progress_page(self):
        page = QWidget(self.stack)
        lay = VitreLayout.vertical(page, spacing=10, margins=0)

        # Progress Card
        prog_card = VitreCard(
            parent=page,
            variant="accent",
            orientation="vertical",
            padding=(16, 14, 16, 14),
            spacing=8,
            id="installer_progress_card",
        )

        top_row = VitreLayout.horizontal()
        self.prog_status_lbl = VitreText(
            _("Preparing installation..."),
            size="body",
            weight="semibold",
            variant="primary",
            parent=prog_card,
        )
        top_row.add_widget(self.prog_status_lbl, 1)

        self.prog_pct_lbl = VitreText(
            "0%",
            size=14,
            weight="bold",
            variant="accent",
            parent=prog_card,
        )
        top_row.add_widget(self.prog_pct_lbl, 0)
        prog_card.add_layout(top_row)

        self.progress_bar = VitreProgressBar(
            parent=prog_card,
            size="normal",
            variant="accent",
            id="installer_progress_bar",
        )
        self.progress_bar.set_range(0, 1000)
        self.progress_bar.set_value(0)
        prog_card.add_widget(self.progress_bar)

        # 6-Phase 2-Row Checklist
        phases_row1 = VitreLayout.horizontal(spacing=10)
        phases_row2 = VitreLayout.horizontal(spacing=10)

        phase_names = self._get_phase_titles()
        self._phase_labels.clear()
        for idx, pname in enumerate(phase_names):
            lbl = VitreText(f"○  {pname}", size="caption", weight="medium", variant="muted", parent=prog_card)
            self._phase_labels.append(lbl)
            if idx < 3:
                phases_row1.add_widget(lbl, 1)
            else:
                phases_row2.add_widget(lbl, 1)

        prog_card.add_layout(phases_row1)
        prog_card.add_layout(phases_row2)
        lay.add_widget(prog_card, 0)

        # Live Terminal Output Log (VitreLogView)
        self.log_view = VitreLogView(parent=page, id="installer_log_view")
        lay.add_widget(self.log_view, 1)

        self.stack.add_page(page)

    @staticmethod
    def _get_phase_titles() -> List[str]:
        return [
            _("1. Disk & Subvolumes"),
            _("2. System Image Copy"),
            _("3. Fstab & Locale"),
            _("4. User & Initramfs"),
            _("5. GRUB2 & Snapshot"),
            _("6. Finalize & Sync"),
        ]

    def refresh_summary(self):
        """Populates the 4 summary cards with current InstallConfig selections."""
        cfg = self.cfg
        self.body_locale.setText(
            f"• {_('Language')}: {cfg.locale}\n"
            f"• {_('Keyboard Layout')}: {cfg.kb_display}\n"
            f"• {_('Keymap Code')}: {cfg.kb_layout}" + (f" ({cfg.kb_variant})" if cfg.kb_variant else "")
        )
        self.body_tz.setText(
            f"• {_('Region')}: {cfg.region}\n"
            f"• {_('City')}: {cfg.city.replace('_', ' ')}\n"
            f"• {_('System Timezone')}: {cfg.timezone}"
        )

        boot_mode = "UEFI (/boot/efi • FAT32)" if cfg.is_uefi else "Legacy BIOS (MBR / GPT BIOS Boot)"
        if cfg.filesystem == "btrfs":
            fs_line = "Btrfs (@, @home, @snapshots)"
            snap_line = _("Enabled (Initial Snapshot + GRUB Backup Snapshot Menu)") if cfg.create_initial_snapshot else _("GRUB Backup Snapshot Menu Enabled")
        else:
            fs_line = "ext4 (Standard Journaling)"
            snap_line = _("Disabled (ext4 selected)")

        target_desc = (
            f"{cfg.target_disk_path} ({format_bytes(cfg.target_disk_size_bytes)})"
            if cfg.partition_mode == "auto"
            else f"/ -> {cfg.manual_root_part}"
        )
        self.body_disk.setText(
            f"• {_('Mode')}: {_('Automatic (Erase Disk)') if cfg.partition_mode == 'auto' else _('Manual Partitioning')}\n"
            f"• {_('Target')}: {target_desc}\n"
            f"• {_('File System')}: {fs_line}\n"
            f"• {_('Bootloader')}: GRUB2 ({boot_mode})\n"
            f"• {_('Snapshots')}: {snap_line}"
        )

        self.body_user.setText(
            f"• {_('Full Name')}: {cfg.full_name or cfg.username}\n"
            f"• {_('Username')}: {cfg.username}\n"
            f"• {_('Hostname')}: {cfg.hostname}\n"
            f"• {_('Auto-Login')}: {_('Enabled') if cfg.autologin else _('Disabled (Ask Password)')}"
        )

    def is_installing(self) -> bool:
        return self._is_installing

    def start_installation(self):
        if self._is_installing:
            return
        self._is_installing = True
        self.stack.set_current_index(1)
        self.log_view.clear_log()
        self.progress_bar.set_value(0)
        self.prog_pct_lbl.setText("0%")
        self._on_phase_changed(0)
        self.install_started.emit()

        self.worker = InstallationWorker(self.cfg, simulate=self.simulate, parent=self)
        self.worker.progress.connect(self._on_progress)
        self.worker.phase_changed.connect(self._on_phase_changed)
        self.worker.log_line.connect(self._on_log_line)
        self.worker.finished.connect(self._on_finished)
        self.worker.start()

    def _on_progress(self, pct: float, status: str):
        self.progress_bar.set_value(int(pct * 10))
        self.prog_pct_lbl.setText(f"{pct:.0f}%")
        self.prog_status_lbl.setText(status)

    def _on_phase_changed(self, active_phase: int):
        titles = self._get_phase_titles()
        for idx, lbl in enumerate(self._phase_labels):
            t = titles[idx] if idx < len(titles) else ""
            if idx < active_phase:
                lbl.setText(f"✓  {t}")
                lbl.set_variant("success")
                lbl.set_weight("semibold")
            elif idx == active_phase:
                lbl.setText(f"●  {t}")
                lbl.set_variant("accent")
                lbl.set_weight("bold")
            else:
                lbl.setText(f"○  {t}")
                lbl.set_variant("muted")
                lbl.set_weight("medium")

    def _on_log_line(self, line: str):
        self.log_view.append_line(line)

    def _on_finished(self, ok: bool, msg: str):
        self._is_installing = False
        if ok:
            self._on_phase_changed(6)
            self.install_succeeded.emit(msg)
        else:
            self.prog_status_lbl.setText(f"{_('Installation Error')}: {msg}")
            self.prog_status_lbl.set_variant("danger")
            self.install_failed.emit(msg)

    def is_valid(self) -> Tuple[bool, str]:
        return True, _("Ready to install ArtanOS")

    def retranslate_ui(self):
        self.warn_lbl.setText(
            _("Review your installation settings carefully. Clicking 'Install Now' will format the selected target partitions and install ArtanOS.")
        )
        self.title_locale.setText(_("Language & Keyboard"))
        self.title_tz.setText(_("Timezone & Region"))
        self.title_disk.setText(_("Disk, File System & GRUB2"))
        self.title_user.setText(_("User Account & Hostname"))
        self.refresh_summary()


__all__ = ["SummaryInstallStep"]
