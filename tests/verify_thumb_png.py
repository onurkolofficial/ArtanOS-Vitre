"""Validates the PNG emitted by the C encoder without trusting the encoder.

Checks structure by hand (signature, chunk CRCs, IHDR fields), then decodes
the IDAT with Python's own zlib and compares every pixel against the gradient
the harness was told to draw. That catches a flipped image, a wrong stride
and an off-by-one in the deflate framing.
"""
import binascii
import struct
import sys
import zlib

import os

W, H = 168, 104
PNG_PATH = os.environ.get("THUMB_TEST_PNG", "/tmp/thumb_test.png")
data = open(PNG_PATH, "rb").read()

# --- signature ---
assert data[:8] == b"\x89PNG\r\n\x1a\n", "bozuk imza"

# --- chunks ---
pos = 8
idat = b""
seen = []
while pos < len(data):
    (length,) = struct.unpack(">I", data[pos:pos + 4])
    ctype = data[pos + 4:pos + 8]
    payload = data[pos + 8:pos + 8 + length]
    (crc,) = struct.unpack(">I", data[pos + 8 + length:pos + 12 + length])
    expect = binascii.crc32(ctype + payload) & 0xFFFFFFFF
    assert crc == expect, f"{ctype} CRC hatasi: {crc:#x} != {expect:#x}"
    seen.append(ctype.decode())
    if ctype == b"IHDR":
        w, h, depth, colour, comp, filt, inter = struct.unpack(">IIBBBBB", payload)
    elif ctype == b"IDAT":
        idat += payload
    pos += 12 + length

print("chunklar:", seen)
assert seen == ["IHDR", "IDAT", "IEND"], f"chunk sirasi: {seen}"
assert (w, h) == (W, H), f"boyut {w}x{h} != {W}x{H}"
assert (depth, colour, comp, filt, inter) == (8, 6, 0, 0, 0), "IHDR alanlari"
print(f"IHDR: {w}x{h} depth={depth} renk={colour} (RGBA) OK")

# --- zlib stream ---
raw = zlib.decompress(idat)
stride = w * 4
assert len(raw) == (stride + 1) * h, f"beklenen {((stride)+1)*h}, alinan {len(raw)}"
print(f"zlib acildi: {len(raw)} bayt, beklendigiyle ayni OK")

# --- piksel dogrulugu ---
bad = 0
for y in range(h):
    base = y * (stride + 1)
    assert raw[base] == 0, f" satir {y} filtre bayti {raw[base]} != 0"
    for x in range(w):
        r, g, b, a = raw[base + 1 + x * 4: base + 1 + x * 4 + 4]
        exp = (x * 255 // (w - 1), y * 255 // (h - 1), 128,
               255 if x < w // 2 else 64)
        if (r, g, b, a) != exp:
            bad += 1
            if bad <= 3:
                print(f"  piksel ({x},{y}) = {(r,g,b,a)}, beklenen {exp}")

print(f"piksel sayisi: {w*h}, hatali: {bad}")
assert bad == 0, "piksel hatalari var"
print("SONUC: PNG GECERLI VE TUM PIKSELLER DOGRU")
