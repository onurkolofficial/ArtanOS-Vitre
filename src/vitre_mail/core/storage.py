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

from src.vitre_mail.core.models import Account, AccountType, MailMessage, Attachment, FolderType
from src.vitre_shell.core.i18n import _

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
        """Loads data from disk or initializes empty store."""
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
                # Persisted across processes so the shell poller and the mail
                # window do not both notify for the same message.
                self._notified_msg_ids.update(data.get("notified_ids", []))
                return
            except Exception as e:
                logger.error(f"Error loading mail data from {self.data_file}: {e}")

        # Start clean with empty store
        self._accounts = {}
        self._messages = {}
        self.save()

    def reload(self) -> None:
        """Reloads accounts and messages written by another app process.

        The shell's background mail service and the mail window each own a
        MailStorage instance. Without this, the background poller keeps a
        stale snapshot and never sees accounts or messages created by the UI.
        """
        if self.data_file.exists():
            self._load()

    def save(self):
        """Persists current state to JSON file."""
        try:
            self.data_file.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "version": 1,
                "accounts": [a.to_dict() for a in self._accounts.values()],
                "messages": [m.to_dict() for m in self._messages.values()],
                "notified_ids": sorted(self._notified_msg_ids),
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

    def mark_read(self, msg_id: str, is_read: bool = True) -> bool:
        """Convenience alias for set_read_status."""
        return self.set_read_status(msg_id, is_read)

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

    def get_unread_count(self, account_id: Optional[str] = None, folder: str = FolderType.INBOX) -> int:
        """Convenience method returning unread count for a specific folder."""
        counts = self.get_unread_counts(account_id)
        return counts.get(folder, 0)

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
        recipients = [r.strip() for r in (msg.recipient_email or "").split(",") if r.strip()]
        if acc and acc.outgoing_server and acc.password and recipients:
            try:
                import smtplib
                from email.mime.multipart import MIMEMultipart
                from email.mime.text import MIMEText

                # Port 465 is implicit TLS; 587/25 use STARTTLS.
                if acc.use_ssl and int(acc.outgoing_port or 0) == 465:
                    smtp_obj = smtplib.SMTP_SSL(
                        acc.outgoing_server, acc.outgoing_port, timeout=8
                    )
                else:
                    smtp_obj = smtplib.SMTP(
                        acc.outgoing_server, acc.outgoing_port, timeout=8
                    )
                    if acc.use_ssl:
                        smtp_obj.starttls()
                smtp_obj.login(acc.email, acc.password)

                mime = MIMEMultipart("alternative")
                mime["Subject"] = msg.subject
                mime["From"] = f"{acc.name} <{acc.email}>"
                mime["To"] = ", ".join(recipients)
                if msg.cc:
                    mime["Cc"] = ", ".join(msg.cc)
                if msg.body_text:
                    mime.attach(MIMEText(msg.body_text, "plain", "utf-8"))
                if msg.body_html:
                    mime.attach(MIMEText(msg.body_html, "html", "utf-8"))

                smtp_obj.sendmail(
                    acc.email,
                    recipients + list(msg.cc or []) + list(msg.bcc or []),
                    mime.as_string(),
                )
                smtp_obj.quit()
                logger.info(f"Email sent via real SMTP to {', '.join(recipients)}")
            except Exception as e:
                logger.warning(f"SMTP delivery failed, but message stored locally: {e}")

        return True

    def check_for_new_messages(self) -> List[MailMessage]:
        """
        Polls configured accounts and local inbox for incoming unread messages.
        Returns a list of newly arrived unread messages that have not been notified yet.
        """
        new_msgs: List[MailMessage] = []

        # 0. Pick up changes made by another process (mail window / shell).
        self.reload()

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

        if new_msgs:
            # Persist the dedupe set so another Vitre process (mail window vs
            # shell service) does not raise the same notification again.
            self.save()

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
                        from email.utils import parseaddr
                        sender_name, sender_addr = parseaddr(sender)
                        mid = f"imap_{acc.id}_{num.decode()}"

                        m = MailMessage(
                            id=mid,
                            account_id=acc.id,
                            folder=FolderType.INBOX,
                            sender_name=sender_name or sender_addr or sender,
                            sender_email=sender_addr or sender,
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

