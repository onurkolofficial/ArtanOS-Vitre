# -*- coding: utf-8 -*-
"""
Vitre Screen Recorder - Native Wayland Screen Capture (wlr-screencopy-unstable-v1)
Provides zero-dependency desktop framebuffer capture on Arvit and wlroots-based
Wayland compositors, with grim CLI fallback.
"""

from __future__ import annotations

import mmap
import os
import shutil
import socket
import struct
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QImage, QPixmap, QGuiApplication

# Wayland & DRM fourcc pixel formats supported by QImage
WL_SHM_FORMAT_ARGB8888 = 0
WL_SHM_FORMAT_XRGB8888 = 1
DRM_FORMAT_ARGB8888 = 0x34325241
DRM_FORMAT_XRGB8888 = 0x34325258
DRM_FORMAT_ABGR8888 = 0x34324241
DRM_FORMAT_XBGR8888 = 0x34324258
DRM_FORMAT_BGR888 = 0x34324742
DRM_FORMAT_RGB888 = 0x34324752

ZWLR_SCREENCOPY_FRAME_V1_FLAGS_Y_INVERT = 1


def is_wayland_session() -> bool:
    """Returns True when running under a Wayland display server (excluding offscreen tests)."""
    qpa = (os.environ.get("QT_QPA_PLATFORM") or "").strip().lower()
    if qpa == "offscreen":
        return False
    try:
        app = QGuiApplication.instance()
        if app and app.platformName().lower() == "offscreen":
            return False
        if app and "wayland" in app.platformName().lower():
            return True
    except Exception:
        pass
    return bool(os.environ.get("WAYLAND_DISPLAY"))


def _wayland_socket_path() -> Optional[str]:
    wl_disp = os.environ.get("WAYLAND_DISPLAY")
    if not wl_disp:
        return None
    if os.path.isabs(wl_disp):
        return wl_disp if os.path.exists(wl_disp) else None
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
    cand = os.path.join(runtime_dir, wl_disp)
    return cand if os.path.exists(cand) else None


def _pack_string(s: str) -> bytes:
    raw = s.encode("utf-8") + b"\x00"
    pad = (4 - (len(raw) % 4)) % 4
    return struct.pack("<I", len(raw)) + raw + (b"\x00" * pad)


def _unpack_string(payload: bytes, offset: int) -> Tuple[str, int]:
    (slen,) = struct.unpack_from("<I", payload, offset)
    offset += 4
    raw = payload[offset:offset + max(0, slen - 1)]
    padded = (slen + 3) & ~3
    return raw.decode("utf-8", errors="ignore"), offset + padded


def _wl_msg(obj_id: int, opcode: int, body: bytes = b"") -> bytes:
    size = 8 + len(body)
    return struct.pack("<II", obj_id, (size << 16) | (opcode & 0xFFFF)) + body


def _create_shm_fd(size: int) -> int:
    if hasattr(os, "memfd_create"):
        try:
            fd = os.memfd_create("vitre-screcorder", 0)
            os.ftruncate(fd, size)
            return fd
        except OSError:
            pass
    tmp = tempfile.TemporaryFile(dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
    fd = os.dup(tmp.fileno())
    tmp.close()
    os.ftruncate(fd, size)
    return fd


class _WaylandWireReader:
    """Incremental Wayland wire-protocol message reader."""

    def __init__(self, sock: socket.socket):
        self.sock = sock
        self.buf = bytearray()

    def next_message(self) -> Tuple[int, int, bytes]:
        while len(self.buf) < 8:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise EOFError("Wayland socket closed")
            self.buf.extend(chunk)
        obj_id, word = struct.unpack_from("<II", self.buf, 0)
        size = (word >> 16) & 0xFFFF
        opcode = word & 0xFFFF
        if size < 8:
            raise ValueError(f"Invalid Wayland message size: {size}")
        while len(self.buf) < size:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise EOFError("Wayland socket closed mid-message")
            self.buf.extend(chunk)
        payload = bytes(self.buf[8:size])
        del self.buf[:size]
        return obj_id, opcode, payload


def _shm_buffer_to_qimage(
    data: bytes,
    wl_format: int,
    width: int,
    height: int,
    stride: int,
    y_invert: bool,
) -> Optional[QImage]:
    """Converts a Wayland SHM pixel buffer into a standalone RGBA QImage."""
    if width <= 0 or height <= 0 or stride <= 0:
        return None

    img: Optional[QImage] = None
    if wl_format in (WL_SHM_FORMAT_ARGB8888, DRM_FORMAT_ARGB8888):
        img = QImage(data, width, height, stride, QImage.Format.Format_ARGB32).copy()
    elif wl_format in (WL_SHM_FORMAT_XRGB8888, DRM_FORMAT_XRGB8888):
        img = QImage(data, width, height, stride, QImage.Format.Format_RGB32).copy()
    elif wl_format in (DRM_FORMAT_ABGR8888,):
        # Little-endian ABGR8888 in memory is R, G, B, A bytes -> Format_RGBA8888
        img = QImage(data, width, height, stride, QImage.Format.Format_RGBA8888).copy()
    elif wl_format in (DRM_FORMAT_XBGR8888,):
        img = QImage(data, width, height, stride, QImage.Format.Format_RGBX8888).copy()
    elif wl_format == DRM_FORMAT_RGB888:
        img = QImage(data, width, height, stride, QImage.Format.Format_BGR888).copy()
    elif wl_format == DRM_FORMAT_BGR888:
        img = QImage(data, width, height, stride, QImage.Format.Format_RGB888).copy()

    if img is None or img.isNull():
        return None

    if y_invert:
        if hasattr(img, "flipped"):
            img = img.flipped(Qt.Orientation.Vertical)
        else:
            img = img.mirrored(False, True)
    return img


def capture_via_wlr_screencopy(
    output_index: int = 0,
    overlay_cursor: bool = False,
    timeout: float = 2.0,
) -> Optional[QImage]:
    """
    Captures the active Wayland output directly via zwlr_screencopy_manager_v1.
    Works with Arvit and any wlroots compositor even when `grim` is not installed.
    """
    sock_path = _wayland_socket_path()
    if not sock_path:
        return None

    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    shm_fd: Optional[int] = None
    mm: Optional[mmap.mmap] = None

    try:
        sock.connect(sock_path)
        reader = _WaylandWireReader(sock)

        # Object IDs:
        # 1 = wl_display
        # 2 = wl_registry
        # 3 = initial wl_callback (sync)
        # 4 = wl_shm
        # 5 = wl_output
        # 6 = zwlr_screencopy_manager_v1
        # 7 = zwlr_screencopy_frame_v1
        # 8 = wl_shm_pool
        # 9 = wl_buffer
        sock.sendall(
            _wl_msg(1, 1, struct.pack("<I", 2))  # wl_display.get_registry(2)
            + _wl_msg(1, 0, struct.pack("<I", 3))  # wl_display.sync(3)
        )

        globals_map: Dict[str, List[Tuple[int, int]]] = {}
        while True:
            obj_id, opcode, payload = reader.next_message()
            if obj_id == 1 and opcode == 0:
                return None  # wl_display.error
            if obj_id == 2 and opcode == 0:
                name = struct.unpack_from("<I", payload, 0)[0]
                iface, off = _unpack_string(payload, 4)
                version = struct.unpack_from("<I", payload, off)[0]
                globals_map.setdefault(iface, []).append((name, version))
            elif obj_id == 3 and opcode == 0:
                break  # wl_callback.done

        if "wl_shm" not in globals_map or "wl_output" not in globals_map:
            return None
        if "zwlr_screencopy_manager_v1" not in globals_map:
            return None

        shm_name, _shm_ver = globals_map["wl_shm"][0]
        outputs = globals_map["wl_output"]
        out_name, out_ver = outputs[output_index] if 0 <= output_index < len(outputs) else outputs[0]
        sc_name, sc_ver = globals_map["zwlr_screencopy_manager_v1"][0]
        sc_bind_ver = min(sc_ver, 3)

        bind_msgs = (
            _wl_msg(2, 0, struct.pack("<I", shm_name) + _pack_string("wl_shm") + struct.pack("<II", 1, 4))
            + _wl_msg(2, 0, struct.pack("<I", out_name) + _pack_string("wl_output") + struct.pack("<II", min(out_ver, 4), 5))
            + _wl_msg(2, 0, struct.pack("<I", sc_name) + _pack_string("zwlr_screencopy_manager_v1") + struct.pack("<II", sc_bind_ver, 6))
            # capture_output(frame=7, overlay_cursor, output=5)
            + _wl_msg(6, 0, struct.pack("<IiI", 7, 1 if overlay_cursor else 0, 5))
        )
        sock.sendall(bind_msgs)

        # Wait for SHM buffer specification
        shm_spec: Optional[Tuple[int, int, int, int]] = None
        while True:
            obj_id, opcode, payload = reader.next_message()
            if obj_id == 1 and opcode == 0:
                return None
            if obj_id == 7:
                if opcode == 0:  # buffer(format, width, height, stride)
                    fmt, w, h, stride = struct.unpack_from("<IIII", payload, 0)
                    if shm_spec is None or fmt in (
                        WL_SHM_FORMAT_ARGB8888,
                        WL_SHM_FORMAT_XRGB8888,
                        DRM_FORMAT_ARGB8888,
                        DRM_FORMAT_XRGB8888,
                        DRM_FORMAT_ABGR8888,
                        DRM_FORMAT_XBGR8888,
                    ):
                        shm_spec = (fmt, w, h, stride)
                    if sc_bind_ver < 3:
                        break
                elif opcode == 3:  # failed
                    return None
                elif opcode == 5:  # buffer_done (v3)
                    break

        if not shm_spec:
            return None

        fmt, w, h, stride = shm_spec
        buf_size = stride * h
        if buf_size <= 0:
            return None

        shm_fd = _create_shm_fd(buf_size)
        mm = mmap.mmap(shm_fd, buf_size, mmap.MAP_SHARED, mmap.PROT_READ | mmap.PROT_WRITE)

        # Send wl_shm.create_pool(8, fd, buf_size) with SCM_RIGHTS
        create_pool = _wl_msg(4, 0, struct.pack("<Ii", 8, buf_size))
        sock.sendmsg([create_pool], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, struct.pack("i", shm_fd))])

        # Send wl_shm_pool.create_buffer(9, offset=0, w, h, stride, fmt)
        # + zwlr_screencopy_frame_v1.copy(7, buffer=9)
        sock.sendall(
            _wl_msg(8, 0, struct.pack("<IiiiiI", 9, 0, w, h, stride, fmt))
            + _wl_msg(7, 1, struct.pack("<I", 9))
        )

        flags = 0
        ready = False
        while not ready:
            obj_id, opcode, payload = reader.next_message()
            if obj_id == 1 and opcode == 0:
                return None
            if obj_id == 7:
                if opcode == 1:  # flags(uint32)
                    (flags,) = struct.unpack_from("<I", payload, 0)
                elif opcode == 2:  # ready
                    ready = True
                elif opcode == 3:  # failed
                    return None

        mm.seek(0)
        raw_pixels = mm.read(buf_size)

        # Cleanly destroy frame, buffer, pool
        try:
            sock.sendall(
                _wl_msg(7, 0)  # destroy frame
                + _wl_msg(9, 0)  # destroy buffer
                + _wl_msg(8, 1)  # destroy pool
            )
        except Exception:
            pass

        return _shm_buffer_to_qimage(
            raw_pixels,
            fmt,
            w,
            h,
            stride,
            bool(flags & ZWLR_SCREENCOPY_FRAME_V1_FLAGS_Y_INVERT),
        )
    except Exception:
        return None
    finally:
        if mm is not None:
            try:
                mm.close()
            except Exception:
                pass
        if shm_fd is not None:
            try:
                os.close(shm_fd)
            except Exception:
                pass
        try:
            sock.close()
        except Exception:
            pass


def capture_via_grim(rect: Optional[QRect] = None, save_path: Optional[Path] = None) -> Optional[QPixmap]:
    """Captures the screen or region via `grim` CLI when installed."""
    grim = shutil.which("grim")
    if not grim:
        return None

    temp_file: Optional[Path] = None
    target_path = save_path
    if target_path is None:
        fd, tmp_name = tempfile.mkstemp(prefix="vitre-grim-", suffix=".png")
        os.close(fd)
        temp_file = Path(tmp_name)
        target_path = temp_file

    cmd = [grim]
    if rect and not rect.isNull():
        norm = rect.normalized()
        cmd.extend(["-g", f"{norm.x()},{norm.y()} {norm.width()}x{norm.height()}"])
    cmd.append(str(target_path))

    try:
        res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=6)
        if res.returncode == 0 and target_path.exists() and target_path.stat().st_size > 0:
            pm = QPixmap(str(target_path))
            if not pm.isNull():
                return pm
    except Exception:
        pass
    finally:
        if temp_file is not None and temp_file.exists():
            try:
                temp_file.unlink()
            except Exception:
                pass
    return None


def capture_wayland_pixmap(
    rect: Optional[QRect] = None,
    output_index: int = 0,
    overlay_cursor: bool = False,
) -> Optional[QPixmap]:
    """
    Captures the Wayland desktop using native wlr-screencopy first, then `grim`.
    If `rect` is given, crops cleanly accounting for display scaling.
    """
    img = capture_via_wlr_screencopy(output_index=output_index, overlay_cursor=overlay_cursor)
    if img is not None and not img.isNull():
        pm = QPixmap.fromImage(img)
        if rect and not rect.isNull():
            pm = crop_pixmap_for_screen(pm, rect, output_index)
        return pm if (pm and not pm.isNull()) else None

    return capture_via_grim(rect=rect)


def crop_pixmap_for_screen(pixmap: QPixmap, rect: QRect, screen_index: int = 0) -> Optional[QPixmap]:
    """Crops `rect` (in logical screen coordinates) from `pixmap` (physical pixels)."""
    if pixmap is None or pixmap.isNull() or rect is None or rect.isNull():
        return None
    norm = rect.normalized()
    if norm.width() <= 1 or norm.height() <= 1:
        return None

    scale_x = 1.0
    scale_y = 1.0
    try:
        screens = QGuiApplication.screens()
        screen = screens[screen_index] if 0 <= screen_index < len(screens) else QGuiApplication.primaryScreen()
        if screen:
            geo = screen.geometry()
            if geo.width() > 0 and geo.height() > 0:
                scale_x = pixmap.width() / float(geo.width())
                scale_y = pixmap.height() / float(geo.height())
                norm = QRect(
                    norm.x() - geo.x(),
                    norm.y() - geo.y(),
                    norm.width(),
                    norm.height(),
                )
    except Exception:
        pass

    crop_rect = QRect(
        max(0, int(round(norm.x() * scale_x))),
        max(0, int(round(norm.y() * scale_y))),
        max(1, int(round(norm.width() * scale_x))),
        max(1, int(round(norm.height() * scale_y))),
    ).intersected(pixmap.rect())

    if crop_rect.isEmpty() or crop_rect.width() <= 1 or crop_rect.height() <= 1:
        return None
    cropped = pixmap.copy(crop_rect)
    return cropped if not cropped.isNull() else None


__all__ = [
    "is_wayland_session",
    "capture_via_wlr_screencopy",
    "capture_via_grim",
    "capture_wayland_pixmap",
    "crop_pixmap_for_screen",
]
