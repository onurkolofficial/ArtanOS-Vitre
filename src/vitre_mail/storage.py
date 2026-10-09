# -*- coding: utf-8 -*-
"""
vitre-mail - Local Persistent Storage & Mail Engine
Handles JSON persistence, seed data, and email operations.
"""

import json
import logging
import os
import shutil
import time
import uuid
from pathlib import Path
from typing import List, Optional, Dict, Any

from .models import Account, AccountType, MailMessage, Attachment, FolderType

logger = logging.getLogger("vitre_mail.storage")


class MailStorage:
    """
    Local JSON-backed persistent store for vitre-mail accounts and messages.
    """

    def __init__(self, data_file: Optional[Path] = None):
        if data_file:
            self.data_file = Path(data_file)
        else:
            base_dir = Path.home() / ".config" / "vitre-mail"
            base_dir.mkdir(parents=True, exist_ok=True)
            self.data_file = base_dir / "mail_data.json"

        self._accounts: Dict[str, Account] = {}
        self._messages: Dict[str, MailMessage] = {}
        self._notified_msg_ids = set()
        self._load()
        # Mark historical messages as notified so they don't spam popups on initial start
        self._notified_msg_ids = set(self._messages.keys())

    def _load(self):
        """Loads data from disk or seeds default accounts/emails."""
        if self.data_file.exists():
            try:
                with open(self.data_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self._accounts = {
                    a["id"]: Account.from_dict(a)
                    for a in data.get("accounts", [])
                }
                self._messages = {
                    m["id"]: MailMessage.from_dict(m)
                    for m in data.get("messages", [])
                }
                if self._accounts:
                    return
            except Exception as e:
                logger.error(f"Error loading mail data from {self.data_file}: {e}")

        # If file didn't exist or was empty, seed with rich realistic data
        self._seed_default_data()
        self.save()

    def save(self):
        """Persists current state to JSON file."""
        try:
            self.data_file.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "version": 1,
                "accounts": [a.to_dict() for a in self._accounts.values()],
                "messages": [m.to_dict() for m in self._messages.values()],
            }
            tmp_file = self.data_file.with_suffix(".tmp")
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            shutil.move(str(tmp_file), str(self.data_file))
        except Exception as e:
            logger.error(f"Failed to save mail data to {self.data_file}: {e}")

    # =========================================================================
    # Accounts API
    # =========================================================================

    def get_accounts(self) -> List[Account]:
        return list(self._accounts.values())

    def get_account(self, acc_id: str) -> Optional[Account]:
        return self._accounts.get(acc_id)

    def add_account(self, account: Account) -> Account:
        if not account.id:
            account.id = f"acc_{uuid.uuid4().hex[:8]}"
        self._accounts[account.id] = account
        self.save()
        return account

    def remove_account(self, acc_id: str) -> bool:
        if acc_id in self._accounts:
            del self._accounts[acc_id]
            # Remove messages belonging to account
            self._messages = {
                m_id: m for m_id, m in self._messages.items() if m.account_id != acc_id
            }
            self.save()
            return True
        return False

    def update_account(self, account: Account) -> bool:
        if account.id in self._accounts:
            self._accounts[account.id] = account
            self.save()
            return True
        return False

    # =========================================================================
    # Messages API
    # =========================================================================

    def get_messages(
        self,
        account_id: Optional[str] = None,
        folder: str = FolderType.INBOX,
        search_query: Optional[str] = None,
        filter_type: str = "all",  # "all", "unread", "starred", "attachment"
    ) -> List[MailMessage]:
        results: List[MailMessage] = []

        for m in self._messages.values():
            # Account filter (None or empty means all accounts)
            if account_id and m.account_id != account_id:
                continue

            # Special folder virtual views
            if folder == FolderType.STARRED:
                if not m.is_starred:
                    continue
            else:
                if m.folder != folder:
                    continue

            # Filter type
            if filter_type == "unread" and m.is_read:
                continue
            if filter_type == "starred" and not m.is_starred:
                continue
            if filter_type == "attachment" and not m.attachments:
                continue

            # Search query
            if search_query:
                q = search_query.strip().lower()
                subj = (m.subject or "").lower()
                sndr = f"{m.sender_name} {m.sender_email}".lower()
                body = (m.body_text or "").lower()
                if q not in subj and q not in sndr and q not in body:
                    continue

            results.append(m)

        # Sort by timestamp descending (newest first)
        results.sort(key=lambda x: x.timestamp, reverse=True)
        return results

    def get_message(self, msg_id: str) -> Optional[MailMessage]:
        return self._messages.get(msg_id)

    def save_message(self, msg: MailMessage) -> MailMessage:
        if not msg.id:
            msg.id = f"msg_{uuid.uuid4().hex[:10]}"
        self._messages[msg.id] = msg
        self.save()
        return msg

    def toggle_star(self, msg_id: str) -> bool:
        if msg_id in self._messages:
            self._messages[msg_id].is_starred = not self._messages[msg_id].is_starred
            self.save()
            return self._messages[msg_id].is_starred
        return False

    def set_read_status(self, msg_id: str, is_read: bool) -> bool:
        if msg_id in self._messages:
            self._messages[msg_id].is_read = is_read
            self.save()
            return True
        return False

    def mark_all_as_read(self, account_id: Optional[str] = None, folder: str = FolderType.INBOX):
        changed = False
        for m in self._messages.values():
            if account_id and m.account_id != account_id:
                continue
            if m.folder == folder and not m.is_read:
                m.is_read = True
                changed = True
        if changed:
            self.save()

    def move_message(self, msg_id: str, target_folder: str) -> bool:
        if msg_id in self._messages:
            self._messages[msg_id].folder = target_folder
            self.save()
            return True
        return False

    def delete_message(self, msg_id: str, permanent: bool = False) -> bool:
        if msg_id in self._messages:
            if permanent or self._messages[msg_id].folder == FolderType.TRASH:
                del self._messages[msg_id]
            else:
                self._messages[msg_id].folder = FolderType.TRASH
            self.save()
            return True
        return False

    def get_unread_counts(self, account_id: Optional[str] = None) -> Dict[str, int]:
        counts: Dict[str, int] = {f: 0 for f in FolderType.ALL}
        total_unread = 0

        for m in self._messages.values():
            if account_id and m.account_id != account_id:
                continue

            if not m.is_read and m.folder not in (FolderType.TRASH, FolderType.SPAM):
                total_unread += 1

            if not m.is_read and m.folder in counts:
                counts[m.folder] += 1

        counts["total"] = total_unread
        return counts

    def get_tags(self) -> List[str]:
        return ["Önemli", "İş", "Proje", "Finans", "Kişisel"]

    def get_messages_by_tag(self, tag: str, account_id: Optional[str] = None) -> List[MailMessage]:
        results = [
            m for m in self._messages.values()
            if tag in m.tags and (not account_id or m.account_id == account_id)
        ]
        results.sort(key=lambda x: x.timestamp, reverse=True)
        return results

    def send_email(self, msg: MailMessage) -> bool:
        """
        Sends an email. Places it in the Sent folder.
        If real SMTP is configured and connected, transmits via smtplib.
        """
        msg.folder = FolderType.SENT
        msg.is_read = True
        msg.timestamp = time.time()
        self.save_message(msg)

        # Optional real SMTP sending attempt
        acc = self.get_account(msg.account_id)
        if acc and acc.outgoing_server and acc.password:
            try:
                import smtplib
                from email.mime.multipart import MIMEMultipart
                from email.mime.text import MIMEText

                smtp_obj = smtplib.SMTP(acc.outgoing_server, acc.outgoing_port, timeout=8)
                if acc.use_ssl:
                    smtp_obj.starttls()
                smtp_obj.login(acc.email, acc.password)

                mime = MIMEMultipart("alternative")
                mime["Subject"] = msg.subject
                mime["From"] = f"{acc.name} <{acc.email}>"
                mime["To"] = msg.recipient_email
                if msg.body_text:
                    mime.attach(MIMEText(msg.body_text, "plain", "utf-8"))
                if msg.body_html:
                    mime.attach(MIMEText(msg.body_html, "html", "utf-8"))

                smtp_obj.sendmail(acc.email, [msg.recipient_email] + msg.cc + msg.bcc, mime.as_string())
                smtp_obj.quit()
                logger.info(f"Email sent via real SMTP to {msg.recipient_email}")
            except Exception as e:
                logger.warning(f"SMTP delivery failed, but message stored locally: {e}")

        return True

    def check_for_new_messages(self) -> List[MailMessage]:
        """
        Polls configured accounts and local inbox for incoming unread messages.
        Returns a list of newly arrived unread messages that have not been notified yet.
        """
        new_msgs: List[MailMessage] = []

        # 1. Check real IMAP servers if configured with password
        for acc in self._accounts.values():
            if acc.incoming_server and acc.password:
                try:
                    fetched = self._fetch_imap_messages(acc)
                    for m in fetched:
                        if m.id not in self._messages:
                            self.save_message(m)
                except Exception as e:
                    logger.debug(f"IMAP poll failed for {acc.email}: {e}")

        # 2. Identify unnotified unread messages in inbox
        for m in self._messages.values():
            if m.folder == FolderType.INBOX and not m.is_read:
                if m.id not in self._notified_msg_ids:
                    self._notified_msg_ids.add(m.id)
                    new_msgs.append(m)

        return new_msgs

    def _fetch_imap_messages(self, acc: Account) -> List[MailMessage]:
        """Optional lightweight IMAP header fetcher."""
        results: List[MailMessage] = []
        try:
            import imaplib
            import email
            from email.header import decode_header

            if acc.use_ssl:
                imap = imaplib.IMAP4_SSL(acc.incoming_server, acc.incoming_port, timeout=5)
            else:
                imap = imaplib.IMAP4(acc.incoming_server, acc.incoming_port, timeout=5)

            imap.login(acc.email, acc.password)
            imap.select("INBOX", readonly=True)

            status, msg_nums = imap.search(None, "UNSEEN")
            if status == "OK" and msg_nums and msg_nums[0]:
                for num in msg_nums[0].split()[-5:]:  # Last 5 unseen
                    res, data = imap.fetch(num, "(RFC822.HEADER)")
                    if res == "OK" and data and isinstance(data[0], tuple):
                        raw_email = data[0][1]
                        msg_obj = email.message_from_bytes(raw_email)

                        def _clean_hdr(val):
                            if not val:
                                return ""
                            parts = decode_header(val)
                            ret = []
                            for p, enc in parts:
                                if isinstance(p, bytes):
                                    ret.append(p.decode(enc or "utf-8", errors="replace"))
                                else:
                                    ret.append(str(p))
                            return "".join(ret)

                        subj = _clean_hdr(msg_obj.get("Subject", ""))
                        sender = _clean_hdr(msg_obj.get("From", ""))
                        mid = f"imap_{acc.id}_{num.decode()}"

                        m = MailMessage(
                            id=mid,
                            account_id=acc.id,
                            folder=FolderType.INBOX,
                            sender_name=sender.split("<")[0].strip() or sender,
                            sender_email=sender,
                            recipient_email=acc.email,
                            subject=subj or _("(Konu yok)"),
                            body_text=_("Sunucudan senkronize edilen ileti."),
                            body_html=f"<p>{_('Sunucudan senkronize edilen ileti.')}</p>",
                            timestamp=time.time(),
                            is_read=False,
                        )
                        results.append(m)

            imap.close()
            imap.logout()
        except Exception as e:
            logger.debug(f"IMAP fetch error for {acc.email}: {e}")
        return results

    def simulate_incoming_mail(
        self,
        account_id: Optional[str] = None,
        subject: str = "Yeni Proje Güncellemesi",
        sender_name: str = "Artan Ekibi",
        sender_email: str = "team@artanos.org",
        body_text: str = "Merhaba, yeni sistem bildirimi ve posta istemcisi entegrasyonu tamamlandı.",
        tags: Optional[List[str]] = None
    ) -> MailMessage:
        """Helper to simulate an incoming email (for demo and testing)."""
        accs = self.get_accounts()
        acc = self.get_account(account_id) if account_id else (accs[0] if accs else None)
        target_acc_id = acc.id if acc else "acc_default"
        target_email = acc.email if acc else "user@vitre.local"

        msg = MailMessage(
            id=f"msg_in_{uuid.uuid4().hex[:8]}",
            account_id=target_acc_id,
            folder=FolderType.INBOX,
            sender_name=sender_name,
            sender_email=sender_email,
            recipient_email=target_email,
            subject=subject,
            body_text=body_text,
            body_html=f"<p>{body_text}</p>",
            timestamp=time.time(),
            is_read=False,
            is_starred=False,
            tags=tags or ["Önemli"],
        )
        self.save_message(msg)
        return msg

    # =========================================================================
    # Realistic Seed Data
    # =========================================================================

    def _seed_default_data(self):
        """Populates realistic accounts and emails for first-run experience."""
        now = time.time()
        hour = 3600
        day = 86400

        # Accounts
        acc_outlook = Account(
            id="acc_outlook",
            name="Onur Kol",
            email="onur.kol@outlook.com",
            type=AccountType.OUTLOOK,
            avatar_color=AccountType.get_color(AccountType.OUTLOOK),
            incoming_server="outlook.office365.com",
            incoming_port=993,
            outgoing_server="smtp.office365.com",
            outgoing_port=587,
            use_ssl=True,
        )

        acc_gmail = Account(
            id="acc_gmail",
            name="Onur Kol",
            email="onurkol.dev@gmail.com",
            type=AccountType.GMAIL,
            avatar_color=AccountType.get_color(AccountType.GMAIL),
            incoming_server="imap.gmail.com",
            incoming_port=993,
            outgoing_server="smtp.gmail.com",
            outgoing_port=465,
            use_ssl=True,
        )

        acc_hotmail = Account(
            id="acc_hotmail",
            name="Onur Kol",
            email="onur_kol@hotmail.com",
            type=AccountType.HOTMAIL,
            avatar_color=AccountType.get_color(AccountType.HOTMAIL),
            incoming_server="outlook.office365.com",
            incoming_port=993,
            outgoing_server="smtp.office365.com",
            outgoing_port=587,
            use_ssl=True,
        )

        acc_work = Account(
            id="acc_work",
            name="Onur Kol",
            email="onur.kol@artantech.com",
            type=AccountType.WORK,
            avatar_color=AccountType.get_color(AccountType.WORK),
            incoming_server="mail.artantech.com",
            incoming_port=993,
            outgoing_server="smtp.artantech.com",
            outgoing_port=587,
            use_ssl=True,
        )

        acc_school = Account(
            id="acc_school",
            name="Onur Kol",
            email="onur.kol@itu.edu.tr",
            type=AccountType.SCHOOL,
            avatar_color=AccountType.get_color(AccountType.SCHOOL),
            incoming_server="posta.itu.edu.tr",
            incoming_port=993,
            outgoing_server="smtp.itu.edu.tr",
            outgoing_port=587,
            use_ssl=True,
        )

        self._accounts = {
            acc_outlook.id: acc_outlook,
            acc_gmail.id: acc_gmail,
            acc_hotmail.id: acc_hotmail,
            acc_work.id: acc_work,
            acc_school.id: acc_school,
        }

        # Seed Messages
        messages: List[MailMessage] = [
            # 1. OUTLOOK - Inbox (Unread)
            MailMessage(
                id="msg_otl_1",
                account_id="acc_outlook",
                folder=FolderType.INBOX,
                sender_name="GitHub",
                sender_email="notifications@github.com",
                recipient_email="onur.kol@outlook.com",
                subject="[artan-vitre] PR #42 Birleştirildi: Modern Pencere Cam Efekti ve Vitre Shell Entegrasyonu",
                body_text="Merhaba Onur,\n\n'Modern Pencere Cam Efekti ve Vitre Shell Entegrasyonu' başlıklı çekme isteği başarıyla main dalına birleştirildi.\n\nİnceleyen: @artanteam\nTüm otomatik CI testleri ve linter kontrolleri geçti (18/18).\n\nDetayları github.com/onurkolofficial/ArtanOS-Vitre/pull/42 adresinde görüntüleyebilirsiniz.",
                body_html="""<div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #e2e8f0;">
                    <div style="background: rgba(56, 189, 248, 0.12); border-left: 4px solid #38bdf8; padding: 14px 18px; border-radius: 6px; margin-bottom: 20px;">
                        <h3 style="margin: 0 0 6px 0; color: #38bdf8;">Çekme İsteği Birleştirildi (#42)</h3>
                        <p style="margin: 0; color: #94a3b8; font-size: 13px;">artan-vitre / main &bull; @artanteam tarafından onaylandı</p>
                    </div>
                    <p>Merhaba Onur,</p>
                    <p><strong>Modern Pencere Cam Efekti ve Vitre Shell Entegrasyonu</strong> geliştirmesi testlerden başarıyla geçti ve ana depoya eklendi.</p>
                    <ul style="color: #cbd5e1; margin-left: -10px;">
                        <li><strong>SharedBlurProvider:</strong> CPU/GPU optimize edilmiş akrilik arka plan çizimi</li>
                        <li><strong>Vitre Window Manager:</strong> Dahili uygulama yerleştirme desteği</li>
                        <li><strong>Dokunmatik ve Fare Jestleri:</strong> Hızlı ayarlar uzun basma desteği</li>
                    </ul>
                    <div style="margin-top: 24px; padding: 12px; background: rgba(255, 255, 255, 0.04); border-radius: 8px;">
                        <span style="color: #10b981; font-weight: bold;">✔ 18/18 Test Başarılı</span> &mdash; Derleme süresi: 4.2s
                    </div>
                </div>""",
                timestamp=now - (12 * 60),  # 12 minutes ago
                is_read=False,
                is_starred=True,
                tags=["Önemli", "Proje"],
                attachments=[
                    Attachment(id="att_1", name="build-summary-pr42.pdf", size_bytes=245000, mime_type="application/pdf"),
                    Attachment(id="att_2", name="benchmark_results.json", size_bytes=14200, mime_type="application/json"),
                ]
            ),

            # 2. OUTLOOK - Inbox (Read)
            MailMessage(
                id="msg_otl_2",
                account_id="acc_outlook",
                folder=FolderType.INBOX,
                sender_name="Microsoft Hesabı Ekibi",
                sender_email="account-security-noreply@accountprotection.microsoft.com",
                recipient_email="onur.kol@outlook.com",
                subject="Microsoft hesabı güvenlik uyarısı: Başarılı oturum açma (ArtanOS Vitre)",
                body_text="Merhaba Onur Kol,\n\nMicrosoft hesabınızda (onur.kol@outlook.com) yeni bir cihazdan başarılı bir oturum açma algılandı.\n\nCihaz: ArtanOS Linux Desktop (x86_64)\nUygulama: Vitre Mail Client\nKonum: İstanbul, Türkiye\nIP: 88.241.112.50\n\nBu sizseniz herhangi bir işlem yapmanız gerekmez.",
                body_html="""<div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #e2e8f0;">
                    <div style="padding: 16px; border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 8px; background: rgba(2, 132, 199, 0.08);">
                        <h2 style="color: #38bdf8; margin-top: 0;">Yeni cihazda oturum açıldı</h2>
                        <p style="color: #cbd5e1;">Hesabınızda yeni bir cihazdan başarılı bir oturum açma kaydedildi:</p>
                        <table style="width: 100%; border-collapse: collapse; margin: 16px 0;">
                            <tr><td style="color: #94a3b8; padding: 6px 0;">Cihaz:</td><td style="color: #f8fafc; font-weight: 600;">ArtanOS Vitre Desktop</td></tr>
                            <tr><td style="color: #94a3b8; padding: 6px 0;">Uygulama:</td><td style="color: #f8fafc;">Vitre Mail (Yerel İstemci)</td></tr>
                            <tr><td style="color: #94a3b8; padding: 6px 0;">Tarih:</td><td style="color: #f8fafc;">Bugün 14:10</td></tr>
                        </table>
                        <p style="color: #94a3b8; font-size: 13px;">Bu işlemi siz gerçekleştirdiyseniz bu e-postayı dikkate almayabilirsiniz.</p>
                    </div>
                </div>""",
                timestamp=now - (2 * hour),
                is_read=True,
                is_starred=False,
                tags=["Önemli"],
            ),

            # 3. GMAIL - Inbox (Unread)
            MailMessage(
                id="msg_gml_1",
                account_id="acc_gmail",
                folder=FolderType.INBOX,
                sender_name="The Qt Company",
                sender_email="newsletter@qt.io",
                recipient_email="onurkol.dev@gmail.com",
                subject="Qt & PySide 6.8 Yayınlandı: Wayland, HDR Ekran ve Akrilik Bulanıklık Yenilikleri",
                body_text="Merhaba Geliştirici,\n\nPySide6 ve Qt 6.8 sürümü resmen yayınlandı! Bu sürüm masaüstü geliştiricilerine çığır açan özellikler sunuyor:\n- Yerel Wayland Fractional Scaling desteği\n- Donanım hızlandırmalı Arka Plan Bulanıklığı (Backdrop Blur)\n- Optimize edilmiş bellek kullanımı ve hızlı SVG motoru.\n\nİncelemek için qt.io/blog adresini ziyaret edin.",
                body_html="""<div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #e2e8f0;">
                    <div style="background: linear-gradient(135deg, rgba(234, 67, 53, 0.15), rgba(56, 189, 248, 0.15)); padding: 20px; border-radius: 12px; margin-bottom: 20px;">
                        <h2 style="margin: 0 0 10px 0; color: #f8fafc;">PySide6 & Qt 6.8 Resmen Yayında 🚀</h2>
                        <p style="margin: 0; color: #94a3b8;">Linux Masaüstü ve Gömülü Sistemler için Yüksek Performans</p>
                    </div>
                    <p>Sevgili Onur,</p>
                    <p>Linux masaüstü deneyimlerinde pencere kompozisyonu ve modern grafik efektlerini hızlandırmak için geliştirilen Qt 6.8 sürümündeki başlıca yenilikler:</p>
                    <ul>
                        <li><strong>Daha Hızlı SVG Render:</strong> Vektör simgeler %40 daha hızlı yüklenir.</li>
                        <li><strong>Cam Efekti (Acrylic Glass):</strong> X11 ve Wayland üzerinde donanım destekli blur.</li>
                        <li><strong>Modern Tipografi:</strong> Geliştirilmiş subpixel yazı tipi pürüzsüzleştirme.</li>
                    </ul>
                </div>""",
                timestamp=now - (45 * 60),
                is_read=False,
                is_starred=True,
                tags=["Proje", "İş"],
                attachments=[
                    Attachment(id="att_3", name="pyside6_release_highlights.pdf", size_bytes=1840000, mime_type="application/pdf"),
                ]
            ),

            # 4. GMAIL - Inbox (Read)
            MailMessage(
                id="msg_gml_2",
                account_id="acc_gmail",
                folder=FolderType.INBOX,
                sender_name="Google Cloud Platform",
                sender_email="billing-noreply@google.com",
                recipient_email="onurkol.dev@gmail.com",
                subject="Google Cloud Fatura Bildirimi: Eylül 2026 Dönemi Ekstre Özeti",
                body_text="Sayın Müşterimiz,\n\nEylül 2026 dönemi Google Cloud faturanız hazırlanmıştır.\nToplam Tutar: $0.00 (Ücretsiz Paket Kotası Dahilinde)\n\nFatura dökümünü ekteki PDF dosyasından veya Cloud Console üzerinden inceleyebilirsiniz.",
                body_html="""<div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #e2e8f0;">
                    <h3 style="color: #10b981;">Aylık Fatura Özeti: $0.00 USD</h3>
                    <p>Eylül 2026 hesap kullanımınız ücretsiz katman sınırları dahilinde kalmıştır. Herhangi bir ödeme gerekmemektedir.</p>
                    <div style="background: rgba(255, 255, 255, 0.05); padding: 12px; border-radius: 6px; font-family: monospace; font-size: 13px;">
                        Hesap No: GCP-8839-0129-9941<br/>
                        Aktif Projeler: artanos-cloud-sync, vitre-mirror-stream
                    </div>
                </div>""",
                timestamp=now - day,
                is_read=True,
                is_starred=False,
                tags=["Finans"],
                attachments=[
                    Attachment(id="att_4", name="GCP_Invoice_2026_09.pdf", size_bytes=98000, mime_type="application/pdf"),
                ]
            ),

            # 5. HOTMAIL - Inbox (Read)
            MailMessage(
                id="msg_htm_1",
                account_id="acc_hotmail",
                folder=FolderType.INBOX,
                sender_name="Xbox Game Pass",
                sender_email="xbox@engage.xbox.com",
                recipient_email="onur_kol@hotmail.com",
                subject="Xbox Game Pass Ekim Güncellemeleri: Bu Ay Eklenen Yeni Oyunlar",
                body_text="Merhaba Onur,\n\nEkim ayında kütüphaneye eklenen en yeni yapımlar seni bekliyor!\n- Yeni nesil uzay simülasyonları\n- Bağımsız ödüllü macera yapımları\n\nDetaylı liste için Xbox uygulamasını açabilirsin.",
                body_html="""<div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #e2e8f0;">
                    <div style="background: rgba(16, 185, 129, 0.15); border: 1px solid rgba(16, 185, 129, 0.3); padding: 18px; border-radius: 8px;">
                        <h2 style="color: #34d399; margin: 0 0 10px 0;">Game Pass Ekim Listesi Açıklandı 🎮</h2>
                        <p style="margin: 0; color: #cbd5e1;">Bu ay 8 yeni oyun ve genişleme paketi kütüphaneye katıldı.</p>
                    </div>
                </div>""",
                timestamp=now - (2 * day),
                is_read=True,
                is_starred=False,
                tags=["Kişisel"],
            ),

            # 6. İŞ (Artan Technologies) - Inbox (Unread, High Priority)
            MailMessage(
                id="msg_wrk_1",
                account_id="acc_work",
                folder=FolderType.INBOX,
                sender_name="Mühendislik Direktörlüğü",
                sender_email="engineering@artantech.com",
                recipient_email="onur.kol@artantech.com",
                subject="ArtanOS Vitre 2026.4 Sürüm Takvimi ve Yerel Mail İstemcisi Entegrasyonu",
                body_text="Merhaba Onur,\n\nArtanOS Vitre sürüm takvimimize göre 'vitre-mail' yerel e-posta istemcimiz kullanıcı deneyiminin merkezinde yer alacaktır.\n\nBeklentilerimiz:\n1. 3 panelli kompakt ve modern mimari (Hesaplar/Klasörler, İleti Listesi, İçerik Okuyucu)\n2. Outlook, Gmail, Hotmail, İş ve Okul adreslerinin kusursuz çalışması\n3. Vitre sistem teması, pencere yöneticisi ve akrilik cam efekti ile tam uyum.\n\nBugünkü ilerleme raporunu bekliyoruz. İyi çalışmalar!",
                body_html="""<div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #e2e8f0;">
                    <div style="border-left: 4px solid #10b981; padding: 12px 16px; background: rgba(16, 185, 129, 0.08); margin-bottom: 18px; border-radius: 0 8px 8px 0;">
                        <span style="background: #10b981; color: #ffffff; padding: 2px 8px; border-radius: 4px; font-size: 11px; font-weight: bold; text-transform: uppercase;">Yüksek Öncelik</span>
                        <h3 style="margin: 8px 0 4px 0; color: #f8fafc;">Vitre-Mail İstemci Mimarisi</h3>
                    </div>
                    <p>Sevgili Onur,</p>
                    <p>İşletim sistemimiz için geliştirdiğimiz yerel uygulamaların tutarlılığı ve akıcılığı çok kritik. <strong>vitre-mail</strong> ile ilgili beklentiler:</p>
                    <table style="width: 100%; border-collapse: collapse; margin: 16px 0; background: rgba(255,255,255,0.03); border-radius: 8px;">
                        <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
                            <td style="padding: 10px; font-weight: bold; color: #38bdf8;">Sol Panel</td>
                            <td style="padding: 10px; color: #cbd5e1;">Çoklu hesap yönetimi, klasörler, okunmamış rozetleri ve renkli etiketler</td>
                        </tr>
                        <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
                            <td style="padding: 10px; font-weight: bold; color: #38bdf8;">Orta Panel</td>
                            <td style="padding: 10px; color: #cbd5e1;">Arama çubuğu, filtreleme sekmesi (Tümü, Okunmamış, Yıldızlı, Ekli) ve kompakt kartlar</td>
                        </tr>
                        <tr>
                            <td style="padding: 10px; font-weight: bold; color: #38bdf8;">Sağ Panel</td>
                            <td style="padding: 10px; color: #cbd5e1;">Zengin e-posta okuyucu, işlem araç çubuğu, ekler alanı ve hızlı yanıt kutusu</td>
                        </tr>
                    </table>
                    <p>Harika bir iş çıkaracağına eminiz. Başarılar dileriz!</p>
                </div>""",
                timestamp=now - (20 * 60),
                is_read=False,
                is_starred=True,
                tags=["Önemli", "İş", "Proje"],
                attachments=[
                    Attachment(id="att_5", name="vitre_mail_specs_v1.pdf", size_bytes=4200000, mime_type="application/pdf"),
                    Attachment(id="att_6", name="artan_design_tokens.json", size_bytes=8400, mime_type="application/json"),
                ]
            ),

            # 7. İŞ - Sent (Gönderilen)
            MailMessage(
                id="msg_wrk_2",
                account_id="acc_work",
                folder=FolderType.SENT,
                sender_name="Onur Kol",
                sender_email="onur.kol@artantech.com",
                recipient_email="engineering@artantech.com",
                subject="Ynt: ArtanOS Vitre 2026.4 Sürüm Takvimi ve Yerel Mail İstemcisi Entegrasyonu",
                body_text="Merhaba Ekip,\n\nvitre-mail geliştirmesini başlattım. 3 panelli arayüz, Outlook/Gmail/Hotmail/İş/Okul profilleri, hızlı yanıt ve arama mekanizması entegre edildi.\n\nİlk prototip hazır olduğunda test için paylaşacağım.\n\nSaygılarımla,\nOnur Kol",
                body_html="""<div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #e2e8f0;">
                    <p>Merhaba Ekip,</p>
                    <p><strong>vitre-mail</strong> geliştirmesi plana uygun olarak tamamlanıyor. 3 panelli mimari, hesap profilleri ve zengin e-posta okuyucusu tam olarak hazırlandı.</p>
                    <p>Saygılarımla,<br/><strong>Onur Kol</strong><br/><span style="color: #94a3b8; font-size: 13px;">Sistem Yazılım Mimarı | ArtanOS Vitre</span></p>
                </div>""",
                timestamp=now - (5 * 60),
                is_read=True,
                is_starred=False,
                tags=["İş"],
            ),

            # 8. OKUL (İTÜ) - Inbox (Unread)
            MailMessage(
                id="msg_sch_1",
                account_id="acc_school",
                folder=FolderType.INBOX,
                sender_name="İTÜ Öğrenci İşleri Daire Başkanlığı",
                sender_email="ogrenciisleri@itu.edu.tr",
                recipient_email="onur.kol@itu.edu.tr",
                subject="2026-2027 Güz Yarıyılı Tez Çalışması ve Proje Sunum Takvimi",
                body_text="Sayın Onur Kol,\n\nBilgisayar Mühendisliği Bölümü Yüksek Lisans Programı Tez Çalışması ve Proje Ara Rapor sunumları 15-20 Kasım tarihleri arasında gerçekleştirilecektir.\n\nRapor şablonuna ve detaylı takvime ekteki dokümandan erişebilirsiniz.",
                body_html="""<div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #e2e8f0;">
                    <div style="border: 1px solid rgba(124, 58, 237, 0.3); background: rgba(124, 58, 237, 0.08); padding: 16px; border-radius: 8px;">
                        <h3 style="color: #a78bfa; margin-top: 0;">İstanbul Teknik Üniversitesi</h3>
                        <p style="color: #cbd5e1;">Bilgisayar ve Bilişim Fakültesi Öğrencilerimizin Dikkatine:</p>
                        <p>Tez ara rapor teslimleri için son gün: <strong>10 Kasım 2026 Saat 17:00</strong>.</p>
                    </div>
                </div>""",
                timestamp=now - (3 * hour),
                is_read=False,
                is_starred=True,
                tags=["Önemli", "Proje"],
                attachments=[
                    Attachment(id="att_7", name="ITU_Tez_Ara_Rapor_Sablonu.docx", size_bytes=760000, mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
                ]
            ),

            # 9. OKUL - Drafts (Taslak)
            MailMessage(
                id="msg_sch_2",
                account_id="acc_school",
                folder=FolderType.DRAFTS,
                sender_name="Onur Kol",
                sender_email="onur.kol@itu.edu.tr",
                recipient_email="danisman@itu.edu.tr",
                subject="Tez Çalışması Haftalık İlerleme Raporu: GUI Bellek Yönetimi",
                body_text="Sayın Hocam,\n\nBu hafta üzerinde çalıştığım masaüstü pencere yöneticisi ve bellek profilleme sonuçlarını ekte sunuyorum...",
                body_html="""<p>Sayın Hocam,</p><p>Bu hafta üzerinde çalıştığım masaüstü pencere yöneticisi ve bellek profilleme sonuçlarını ekte sunuyorum...</p>""",
                timestamp=now - (6 * hour),
                is_read=True,
                is_starred=False,
                tags=["Proje"],
            ),

            # 10. Spam
            MailMessage(
                id="msg_spm_1",
                account_id="acc_hotmail",
                folder=FolderType.SPAM,
                sender_name="Kripto Fırsatları Bülteni",
                sender_email="noreply@crypto-fast-wealth.xyz",
                recipient_email="onur_kol@hotmail.com",
                subject="Tebrikler! Özel davetiyeniz onaylandı (Önemli)",
                body_text="Özel kazanç bültenine kaydınız onaylanmıştır. Hemen giriş yapın...",
                body_html="""<p>Özel kazanç bültenine kaydınız onaylanmıştır. Hemen giriş yapın...</p>""",
                timestamp=now - (3 * day),
                is_read=False,
                is_starred=False,
            ),

            # 11. Trash (Çöp Kutusu)
            MailMessage(
                id="msg_trs_1",
                account_id="acc_gmail",
                folder=FolderType.TRASH,
                sender_name="Pazarlama Bülteni",
                sender_email="newsletter@generic-shop.com",
                recipient_email="onurkol.dev@gmail.com",
                subject="Haftalık Süper İndirimler Başladı!",
                body_text="Tüm ürünlerde %40'a varan indirimleri kaçırmayın...",
                body_html="""<p>Tüm ürünlerde %40'a varan indirimleri kaçırmayın...</p>""",
                timestamp=now - (4 * day),
                is_read=True,
                is_starred=False,
            ),
        ]

        self._messages = {m.id: m for m in messages}
