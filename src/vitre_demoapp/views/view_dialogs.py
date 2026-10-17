# -*- coding: utf-8 -*-
"""
Vitre Demo App - Dialogs, Modals, Alerts & Notifications Showcase (view_dialogs.py)
Showcases QVitreAlert, QVitreNotification toasts, QVitreFileDialog, and custom menus.
"""

from typing import Optional

from PySide6.QtCore import Qt, QPoint
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
    QFrame, QFileDialog, QColorDialog
)

from src.vitre_ui import (
    QVitreCard, QVitreButton, QVitreAlert, QVitreNotification,
    QVitreMenu, QVitreFileDialog, QVitreColorDialog, QVitreFontDialog
)


class DialogsView(QWidget):
    """Showcases modal dialogs, alerts, toast notifications, and popups."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("background: transparent;")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        main_layout = QVBoxLayout(container)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(16)

        # =====================================================================
        # Section 1: Vitre Alerts (Modal Dialogs)
        # =====================================================================
        card_alerts = QVitreCard(self)
        layout_alerts = QVitreCard.card_layout(card_alerts)

        lbl_al_title = QLabel("Akrilik İletişim Kutuları (QVitreAlert)", self)
        lbl_al_title.setStyleSheet("color: #38bdf8; font-size: 14px; font-weight: 700;")
        layout_alerts.addWidget(lbl_al_title)

        lbl_al_desc = QLabel("Kullanıcıdan onay almak veya sistem mesajı iletmek için kullanılan modern diyaloglar:", self)
        lbl_al_desc.setStyleSheet("color: #94a3b8; font-size: 12px;")
        layout_alerts.addWidget(lbl_al_desc)

        row_alerts = QHBoxLayout()
        row_alerts.setSpacing(12)

        btn_info_alert = QVitreButton("Bilgi Diyaloğu", variant="accent", parent=self)
        btn_info_alert.clicked.connect(self._show_info_alert)

        btn_confirm_alert = QVitreButton("Onay Kutusu (Confirm)", variant="default", parent=self)
        btn_confirm_alert.clicked.connect(self._show_confirm_alert)

        btn_warning_alert = QVitreButton("Uyarı Diyaloğu", variant="default", parent=self)
        btn_warning_alert.clicked.connect(self._show_warning_alert)

        btn_danger_alert = QVitreButton("Kritik Hata Diyaloğu", variant="danger", parent=self)
        btn_danger_alert.clicked.connect(self._show_danger_alert)

        row_alerts.addWidget(btn_info_alert)
        row_alerts.addWidget(btn_confirm_alert)
        row_alerts.addWidget(btn_warning_alert)
        row_alerts.addWidget(btn_danger_alert)
        row_alerts.addStretch()
        layout_alerts.addLayout(row_alerts)

        main_layout.addWidget(card_alerts)

        # =====================================================================
        # Section 2: Notifications (Toast Popups)
        # =====================================================================
        card_notifs = QVitreCard(self)
        layout_notifs = QVitreCard.card_layout(card_notifs)

        lbl_not_title = QLabel("Masaüstü Toast Bildirimleri (QVitreNotification)", self)
        lbl_not_title.setStyleSheet("color: #38bdf8; font-size: 14px; font-weight: 700;")
        layout_notifs.addWidget(lbl_not_title)

        lbl_not_desc = QLabel("Kullanıcının iş akışını bölmeden ekranın köşesinde kayan akrilik bildirimler:", self)
        lbl_not_desc.setStyleSheet("color: #94a3b8; font-size: 12px;")
        layout_notifs.addWidget(lbl_not_desc)

        row_notifs = QHBoxLayout()
        row_notifs.setSpacing(12)

        btn_toast_info = QVitreButton("Bilgi Bildirimi Gönder", variant="accent", parent=self)
        btn_toast_info.clicked.connect(lambda: self._show_toast("İşlem Başarılı", "Dosyalar bulutla başarıyla senkronize edildi."))

        btn_toast_warn = QVitreButton("Uyarı Bildirimi Gönder", variant="default", parent=self)
        btn_toast_warn.clicked.connect(lambda: self._show_toast("Düşük Pil Uyarısı", "Kalan pil seviyesi %15. Şarj cihazını takın."))

        row_notifs.addWidget(btn_toast_info)
        row_notifs.addWidget(btn_toast_warn)
        row_notifs.addStretch()
        layout_notifs.addLayout(row_notifs)

        main_layout.addWidget(card_notifs)

        # =====================================================================
        # Section 3: System File & Color Choosers
        # =====================================================================
        card_pickers = QVitreCard(self)
        layout_pickers = QVitreCard.card_layout(card_pickers)

        lbl_pick_title = QLabel("Sistem Seçici Diyalogları (File, Color, Font)", self)
        lbl_pick_title.setStyleSheet("color: #38bdf8; font-size: 14px; font-weight: 700;")
        layout_pickers.addWidget(lbl_pick_title)

        row_pickers = QHBoxLayout()
        row_pickers.setSpacing(12)

        btn_file_dialog = QVitreButton("Dosya Aç Diyaloğu", variant="default", parent=self)
        btn_file_dialog.clicked.connect(self._show_file_dialog)

        btn_color_dialog = QVitreButton("Renk Seçici", variant="default", parent=self)
        btn_color_dialog.clicked.connect(self._show_color_dialog)

        btn_menu = QVitreButton("Sağ Tık Menüsü Göster", variant="ghost", parent=self)
        btn_menu.clicked.connect(lambda: self._show_context_menu(btn_menu))

        row_pickers.addWidget(btn_file_dialog)
        row_pickers.addWidget(btn_color_dialog)
        row_pickers.addWidget(btn_menu)
        row_pickers.addStretch()
        layout_pickers.addLayout(row_pickers)

        main_layout.addWidget(card_pickers)

        main_layout.addStretch()
        scroll.setWidget(container)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(scroll)

    # =========================================================================
    # Dialog Handlers
    # =========================================================================
    def _show_info_alert(self):
        QVitreAlert.show_alert(
            self,
            title="Artan OS Bilgi",
            message="Vitre Desktop uygulama mimarisi başarıyla başlatıldı ve tüm bileşenler hazır.",
            alert_type=QVitreAlert.ALERT_INFO
        )

    def _show_confirm_alert(self):
        res = QVitreAlert.ask_yes_no(
            self,
            title="Eylemi Onayla",
            message="Bu işlemi onaylamak istiyor musunuz? Değişiklikler anında diske kaydedilecektir."
        )
        if res:
            self._show_toast("Onaylandı", "Kullanıcı işlemi başarıyla onayladı.")

    def _show_warning_alert(self):
        QVitreAlert.show_alert(
            self,
            title="Sistem Uyarısı",
            message="Arka plan optimizasyonu devam ederken CPU kullanımı geçici olarak artabilir.",
            alert_type=QVitreAlert.ALERT_WARNING
        )

    def _show_danger_alert(self):
        QVitreAlert.show_alert(
            self,
            title="Kritik İşlem",
            message="Bu işlem geri alınamaz! Yine de devam etmek istediğinize emin misiniz?",
            alert_type=QVitreAlert.ALERT_DANGER
        )

    def _show_toast(self, title: str, message: str):
        try:
            toast = QVitreNotification(
                title=title,
                message=message,
                duration_ms=3000,
                parent=self.window() or self
            )
            toast.show_toast()
        except Exception:
            # Fallback if notification needs parent window
            QVitreAlert.show_alert(self, title=title, message=message, alert_type=QVitreAlert.ALERT_INFO)

    def _show_file_dialog(self):
        try:
            dlg = QVitreFileDialog(parent=self)
            dlg.exec()
        except Exception:
            # Fallback
            QFileDialog.getOpenFileName(self, "Dosya Seç")

    def _show_color_dialog(self):
        try:
            dlg = QVitreColorDialog(parent=self)
            dlg.exec()
        except Exception:
            QColorDialog.getColor(parent=self)

    def _show_context_menu(self, anchor_widget: QWidget):
        menu = QVitreMenu(parent=self)
        menu.addAction("Yeni Sekme Aç")
        menu.addAction("Panoya Kopyala")
        menu.addSeparator()
        menu.addAction("Özellikleri İncele")
        global_pos = anchor_widget.mapToGlobal(QPoint(0, anchor_widget.height() + 4))
        menu.exec(global_pos)
