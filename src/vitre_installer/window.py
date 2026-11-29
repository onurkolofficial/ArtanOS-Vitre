# -*- coding: utf-8 -*-
"""
Vitre Installer - Main Frosted-Glass Wizard Window (VitreInstallerWindow)
Built 100% with Vitre UI components (VitreWindow, VitreLayout.vertical,
VitreViewStack, VitreButton, VitreMenu, InstallerNavFooter).
"""

from typing import List, Optional
from PySide6.QtCore import Qt, QPoint
from PySide6.QtWidgets import QApplication, QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreWindow,
    VitreLayout,
    VitreViewStack,
    VitreButton,
    VitreMenu,
)
from src.vitre_installer.core.models import InstallConfig
from src.vitre_installer.controllers.installer_controller import InstallerController
from src.vitre_installer.layouts.nav_footer import InstallerNavFooter
from src.vitre_installer.views import (
    WelcomeStep,
    LicenseStep,
    LanguageKeyboardStep,
    TimezoneStep,
    DiskStep,
    UserStep,
    SummaryInstallStep,
    FinishStep,
)


class VitreInstallerWindow(VitreWindow):
    """
    Fixed-size (880x600), centered, non-movable, non-resizable Frosted-Glass
    ArtanOS Installation Wizard Window.
    """

    def __init__(self, simulate: bool = False, parent: Optional[QWidget] = None):
        super().__init__(
            title=_("Install ArtanOS"),
            app_id="vitre-installer",
            icon="artan",
            width=880,
            height=600,
            min_width=880,
            min_height=600,
            show_title=True,
            maximizable=False,
            resizable=False,
            movable=False,
            show_window_controls=False,
            centered_on_screen=True,
            parent=parent,
            id="vitre_installer_window",
        )
        self.simulate = simulate
        self.cfg = InstallConfig()
        self.controller = InstallerController(config=self.cfg, simulate=simulate, parent=self)
        self.backend = self.controller.backend

        self._setup_header_extensions()
        self._build_wizard_body()
        self._center_on_primary_screen()
        self._go_to_step(0)

    def _center_on_primary_screen(self):
        try:
            scr = self.screen() or QApplication.primaryScreen()
            if scr:
                geo = scr.geometry()
                cx = geo.x() + (geo.width() - self.width()) // 2
                cy = geo.y() + (geo.height() - self.height()) // 2
                self.move(cx, cy)
        except Exception:
            pass

    @staticmethod
    def _step_titles() -> List[str]:
        return [
            _("Welcome"),
            _("License"),
            _("Language & Keyboard"),
            _("Date & Time"),
            _("Disk"),
            _("User Account"),
            _("Installation Status"),
            _("Finish"),
        ]

    def _update_step_header(self, idx: int):
        """Shows the current step number and title as a compact header breadcrumb."""
        titles = self._step_titles()
        total = len(titles)
        idx = max(0, min(total - 1, idx))
        crumb = f"{idx + 1}/{total} {titles[idx]}"
        self.header_bar.set_subtitle(crumb)
        self.setWindowTitle(f"{_('Install ArtanOS')} - {crumb}")

    def _setup_header_extensions(self):
        """Embeds only the power & live session menu button in the header actions."""
        self.power_btn = VitreButton(
            text="",
            icon="power",
            variant="secondary",
            parent=self.header_bar,
            id="installer_power_menu_btn",
        )
        self.power_btn.setFixedSize(32, 30)
        self.power_btn.setToolTip(_("Power & Live Session Menu"))
        self.power_btn.clicked.connect(self._show_power_menu)
        self.header_bar.add_action_widget(self.power_btn)

    def _build_wizard_body(self):
        body = QWidget(self)
        body.setObjectName("installerBodyContainer")
        body.setAttribute(Qt.WA_TranslucentBackground, True)
        lay = VitreLayout.vertical(body, spacing=0, margins=0)

        # Central VitreViewStack with the 8 steps
        self.stack = VitreViewStack(body, id="installer_main_stack")
        self.step_welcome = WelcomeStep(self.cfg, self.stack)
        self.step_license = LicenseStep(self.cfg, self.stack)
        self.step_language = LanguageKeyboardStep(self.cfg, self.backend, self.stack)
        self.step_timezone = TimezoneStep(self.cfg, self.stack)
        self.step_disk = DiskStep(self.cfg, self.backend, self.stack)
        self.step_user = UserStep(self.cfg, self.stack)
        self.step_summary = SummaryInstallStep(self.cfg, simulate=self.simulate, parent=self.stack)
        self.step_finish = FinishStep(self.cfg, self.stack)

        self.steps = [
            self.step_welcome,
            self.step_license,
            self.step_language,
            self.step_timezone,
            self.step_disk,
            self.step_user,
            self.step_summary,
            self.step_finish,
        ]
        for s in self.steps:
            self.stack.add_page(s)

        self.step_welcome.validity_changed.connect(self._on_step_validity_changed)
        self.step_license.validity_changed.connect(self._on_step_validity_changed)
        self.step_language.language_changed.connect(self._on_language_changed)
        self.step_language.validity_changed.connect(self._on_step_validity_changed)
        self.step_timezone.validity_changed.connect(self._on_step_validity_changed)
        self.step_disk.validity_changed.connect(self._on_step_validity_changed)
        self.step_user.validity_changed.connect(self._on_step_validity_changed)

        self.step_summary.install_started.connect(self._on_install_started)
        self.step_summary.install_succeeded.connect(self._on_install_succeeded)
        self.step_summary.install_failed.connect(self._on_install_failed)

        self.step_finish.reboot_requested.connect(self._action_reboot)
        self.step_finish.live_session_requested.connect(self._action_switch_to_live)

        lay.add_widget(self.stack, 1)

        # Bottom Fixed Navigation Bar (InstallerNavFooter)
        self.nav_bar = InstallerNavFooter(parent=body)
        self.btn_back = self.nav_bar.btn_back
        self.btn_next = self.nav_bar.btn_next
        self.nav_bar.back_clicked.connect(self._on_back_clicked)
        self.nav_bar.next_clicked.connect(self._on_next_clicked)

        lay.add_widget(self.nav_bar, 0)
        self.set_content_widget(body)

    def _go_to_step(self, idx: int):
        idx = max(0, min(len(self.steps) - 1, idx))
        if idx == 2:
            self.step_language.apply_live_keyboard()
        elif idx == 3:
            self.step_timezone.sync_from_config()
        elif idx == 6:
            self.step_summary.refresh_summary()

        self.stack.set_current_index(idx)
        self._update_step_header(idx)
        self._refresh_nav_controls()

    def _refresh_nav_controls(self):
        idx = self.stack.current_index()
        is_installing = self.step_summary.is_installing()

        if idx == 7:
            self.nav_bar.setVisible(False)
            return

        self.nav_bar.setVisible(True)
        self.btn_back.setEnabled(idx > 0 and not is_installing)

        if idx == 6:
            if is_installing:
                self.btn_next.setEnabled(False)
                self.btn_next.setText(_("Installing..."))
            else:
                self.btn_next.setEnabled(True)
                self.btn_next.setText(_("Install Now"))
        else:
            self.btn_next.setText(f"{_('Next')}  >")

        step_widget = self.steps[idx]
        if hasattr(step_widget, "is_valid"):
            ok, msg = step_widget.is_valid()
            self._on_step_validity_changed(ok, msg)

    def _on_step_validity_changed(self, is_valid: bool, message: str):
        if self.stack.current_index() == 6 and self.step_summary.is_installing():
            return
        self.btn_next.setEnabled(bool(is_valid))
        self.nav_bar.set_status(bool(is_valid), message)

    def _on_back_clicked(self):
        idx = self.stack.current_index()
        if idx > 0 and not self.step_summary.is_installing():
            self._go_to_step(idx - 1)

    def _on_next_clicked(self):
        idx = self.stack.current_index()
        if idx < 6:
            ok, msg = self.steps[idx].is_valid()
            if not ok:
                self._on_step_validity_changed(False, msg)
                return
            self._go_to_step(idx + 1)
        elif idx == 6:
            if not self.step_summary.is_installing():
                self.step_summary.start_installation()

    def _on_install_started(self):
        self.btn_back.setEnabled(False)
        self.btn_next.setEnabled(False)
        self.btn_next.setText(_("Installing..."))
        self.nav_bar.set_status(True, _("Installing ArtanOS to disk. Please do not turn off your computer..."))

    def _on_install_succeeded(self, summary_msg: str):
        self.step_finish.set_completion_details(summary_msg)
        self._go_to_step(7)

    def _on_install_failed(self, err_msg: str):
        self.btn_back.setEnabled(True)
        self.btn_next.setEnabled(True)
        self.btn_next.setText(_("Retry Install"))
        self.nav_bar.set_status(False, f"{_('Failed')}: {err_msg}")

    def _on_language_changed(self, lang_code: str):
        self.retranslate_ui()

    def _show_power_menu(self):
        menu = VitreMenu(parent=self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        if not self.step_summary.is_installing():
            menu.add_action(
                _("Switch to Live Session"),
                self._action_switch_to_live,
                icon_name="desktop",
            )
            menu.add_separator()
        menu.add_action(
            _("Restart Computer"),
            self._action_reboot,
            icon_name="refresh",
        )
        menu.add_action(
            _("Shut Down Computer"),
            self._action_poweroff,
            icon_name="power",
        )
        gp = self.power_btn.mapToGlobal(QPoint(0, self.power_btn.height() + 4))
        menu.exec(gp)

    def _action_switch_to_live(self):
        if self.step_summary.is_installing():
            return
        self.controller.switch_to_live_session()
        self.close()
        QApplication.quit()

    def _action_reboot(self):
        self.controller.reboot_system()
        self.close()
        QApplication.quit()

    def _action_poweroff(self):
        self.controller.poweroff_system()
        self.close()
        QApplication.quit()

    def retranslate_ui(self, *args):
        super().retranslate_ui(*args)
        self.set_title(_("Install ArtanOS"))
        self.power_btn.setToolTip(_("Power & Live Session Menu"))
        self._update_step_header(self.stack.current_index())
        for s in self.steps:
            if hasattr(s, "retranslate_ui"):
                s.retranslate_ui()
        self._refresh_nav_controls()
