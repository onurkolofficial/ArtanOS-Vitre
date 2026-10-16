"""Drives the shell side of THUMB against a fake compositor socket.

Windows Python has no AF_UNIX here, so socket.socket is replaced by a stub
that replays exactly the bytes the C side writes. What is actually under test
is the risky part: parsing the length-prefixed header, reading exactly <len>
bytes when the payload itself contains newlines, decoding the PNG, and not
re-querying on every hover.
"""
import os
import sys
import types

sys.path.insert(0, r"C:\Onur\_ArtanOS_Vitre")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PNG_PATH = os.environ.get("THUMB_TEST_PNG", r"/tmp/thumb_test.png")
with open(PNG_PATH, "rb") as fh:
    PNG = fh.read()
print(f"sahte PNG: {len(PNG)} bayt")

from PySide6.QtWidgets import QApplication  # noqa: E402
from PySide6.QtGui import QPixmap  # noqa: E402

app = QApplication.instance() or QApplication([])

from src.vitre_shell.services import external_windows as ew  # noqa: E402

SENT = []
PAYLOAD = {"body": PNG}


class _FakeSock:
    """Replays the compositor's reply in arbitrarily small chunks.

    Chunking matters: a reader that trusted a single recv() would pass with
    one big send and fail here.
    """

    def __init__(self, *a, **k):
        self._buf = b""
        self._mode = "send"

    def settimeout(self, t):
        pass

    def connect(self, p):
        pass

    def sendall(self, data):
        SENT.append(data.decode())
        self._mode = "recv"
        hdr = f"THUMBOK:{len(PAYLOAD['body'])}\n".encode()
        self._buf = hdr + PAYLOAD["body"]

    def recv(self, n):
        # Honour n like a real socket, and chunk small so the reader's
        # loop is forced to run many times.
        take = min(n, 997, len(self._buf))
        out, self._buf = self._buf[:take], self._buf[take:]
        return out

    def close(self):
        pass


fake_mod = types.SimpleNamespace(
    socket=_FakeSock, AF_UNIX=1, SOCK_STREAM=1)
ew.socket = fake_mod
ew.external_windows_service._get_arvit_sock = lambda: "irrelevant"

# --- 1. raw fetch -----------------------------------------------------
# arvit publishes window ids as "%p" hex strings (control.c), and the shell
# stores them verbatim, so an id is a hex string like this in production.
WIN_ID = "0x7f2ab3c40d90"
got = ew.external_windows_service.thumbnail(WIN_ID, 168, 104)
assert got is not None, "thumbnail() None dondu"
assert got == PNG, f"bayt farki: {len(got)} != {len(PNG)}"
print(f"1. thumbnail() {len(got)} bayt, byte-for-byte ayni  OK")
assert SENT[-1] == f"THUMB:{WIN_ID}:168x104\n", f"komut yanlis: {SENT[-1]!r}"
print(f"   komut: {SENT[-1]!r}  OK  (C tarafi %p ile onaltiilik bekliyor)")

# --- 2. decoded by Qt -------------------------------------------------
pm = QPixmap()
assert pm.loadFromData(got, "PNG") and not pm.isNull(), "Qt PNG yukleyemedi"
print(f"2. Qt decode {pm.width()}x{pm.height()}  OK")

# --- 3. through ExternalWindowItem.grab() ---------------------------
w = ew.ExternalWindowItem(win_id=WIN_ID, title="Test", app_id="vitre-test")
g = w.grab()
assert g is not None and not g.isNull(), "grab() bos pixmap dondu"
print(f"3. grab() -> {g.width()}x{g.height()}  OK")

# --- 4. cached: second grab must not re-query -----------------------
before = len(SENT)
w.grab()
assert len(SENT) == before, "obellege kurali calismiyor"
print(f"4. onbellek: ikinci grab() sokete gitmedi ({before} sorgu)  OK")

# --- 5. invalidate forces a refetch ---------------------------------
w.invalidate_thumbnail()
w.grab()
assert len(SENT) == before + 1, "invalidate_thumbnail refetch tetiklemedi"
print("5. invalidate_thumbnail() yeniden sorgulatti  OK")

# --- 6. THUMBERR -> fallback, bounded retries -----------------------
PAYLOAD["body"] = b""


class _ErrSock(_FakeSock):
    def sendall(self, data):
        SENT.append(data.decode())
        self._buf = b"THUMBERR\n"


ew.socket = types.SimpleNamespace(
    socket=_ErrSock, AF_UNIX=1, SOCK_STREAM=1)
w2 = ew.ExternalWindowItem(win_id="0xdeadbeef", title="NoBuffer", app_id="vitre-x")
before = len(SENT)
for _ in range(8):
    w2.grab()
used = len(SENT) - before
assert w2._thumb_failed, "basarisizlik isaretlenmedi"
assert used <= ew._THUMB_MAX_ATTEMPTS, \
    f"{used} sorgu, limit {ew._THUMB_MAX_ATTEMPTS}"
assert used >= 1, "hic sorgu yapilmadi"
print(f"6. THUMBERR: {used} sorgu sonra vazgecti  OK")

print("SONUC: SHELL TARAFI GECTI")
