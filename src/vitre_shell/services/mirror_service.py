"""
Screen Mirroring & Streaming Service for Vitre Desktop Environment.
Provides local network screen casting / mirroring via HTTP MJPEG & Web Viewer.
Accessible from any phone, tablet, smart TV, or browser on the local network.
"""

import sys
import time
import json
import socket
import logging
import threading
from typing import Optional, Dict, Any
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from PySide6.QtCore import QObject, Signal, QTimer, QBuffer, QIODevice
from PySide6.QtGui import QImage, QPainter, QColor, QFont
from PySide6.QtWidgets import QApplication

from src.vitre_shell.core.event_bus import bus
from src.vitre_shell.core.i18n import _

logger = logging.getLogger("ArtanOS.MirrorService")


class ReusableThreadingServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


class MirrorHTTPHandler(BaseHTTPRequestHandler):
    """HTTP Request Handler serving the live web viewer, MJPEG stream, snapshots, and status."""

    def log_message(self, format, *args):
        # Suppress routine HTTP access logs to keep terminal quiet
        pass

    def do_GET(self):
        service = self.server.mirror_service  # type: ignore

        if self.path.startswith("/stream.mjpg") or self.path.startswith("/stream"):
            self._handle_mjpeg_stream(service)
        elif self.path.startswith("/snapshot") or self.path.startswith("/screenshot"):
            self._handle_snapshot(service)
        elif self.path.startswith("/api/status") or self.path.startswith("/status"):
            self._handle_status(service)
        else:
            self._handle_web_viewer(service)

    def _handle_mjpeg_stream(self, service: "MirrorService"):
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=--frame")
        self.send_header("Cache-Control", "no-cache, private, no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()

        service._register_client()
        try:
            while service.is_active:
                frame = service.get_latest_frame()
                if frame:
                    header = (
                        b"--frame\r\n"
                        b"Content-Type: image/jpeg\r\n"
                        + f"Content-Length: {len(frame)}\r\n\r\n".encode("ascii")
                    )
                    self.wfile.write(header)
                    self.wfile.write(frame)
                    self.wfile.write(b"\r\n")
                    self.wfile.flush()
                time.sleep(0.033)  # ~30 FPS
        except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError, TimeoutError):
            pass
        except Exception as e:
            logger.debug(f"Client stream error: {e}")
        finally:
            service._unregister_client()

    def _handle_snapshot(self, service: "MirrorService"):
        frame = service.get_latest_frame()
        if frame:
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(frame)))
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
            self.send_header("Content-Disposition", 'inline; filename="screen_snapshot.jpg"')
            self.end_headers()
            try:
                self.wfile.write(frame)
            except Exception:
                pass
        else:
            self.send_response(503)
            self.end_headers()

    def _handle_status(self, service: "MirrorService"):
        data = {
            "active": service.is_active,
            "clients": service.client_count,
            "resolution": service.resolution,
            "fps": 30,
            "port": service.port,
            "url": service.stream_url,
            "ip": service.local_ip,
        }
        body = json.dumps(data, indent=2).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        try:
            self.wfile.write(body)
        except Exception:
            pass

    def _handle_web_viewer(self, service: "MirrorService"):
        html = service.get_web_viewer_html()
        body = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        try:
            self.wfile.write(body)
        except Exception:
            pass


class MirrorService(QObject):
    """
    Manages the Screen Mirroring streaming server and desktop capture.
    Singleton service used across Vitre shell and quick settings.
    """
    state_changed = Signal(bool, str)   # (is_active, stream_url)
    clients_changed = Signal(int)       # (client_count)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._is_active = False
        self._port = 8080
        self._local_ip = "127.0.0.1"
        self._client_count = 0
        self._resolution = "1920x1080"
        self._server: Optional[ReusableThreadingServer] = None
        self._server_thread: Optional[threading.Thread] = None

        self._lock = threading.Lock()
        self._latest_frame_bytes: Optional[bytes] = None
        self._capture_inflight = False
        self._capture_inflight_lock = threading.Lock()
        self._use_wayland_capture = False
        self._capture_failure_logged = False

        # Capture health tracking
        self._capture_fail_count = 0
        self._max_consecutive_failures = 4
        self._capture_interval_ms = 1000   # start conservative (1 FPS idle)
        self._min_capture_interval_ms = 100  # never faster than ~10 FPS
        self._normal_capture_interval_ms = 33  # target ~30 FPS when healthy
        self._last_frame_was_fallback = False

        # Qt-thread capture timer (non-Wayland) or capture scheduler (Wayland)
        self._capture_timer = QTimer(self)
        self._capture_timer.timeout.connect(self._on_capture_tick)

    @property
    def is_active(self) -> bool:
        return self._is_active

    @property
    def port(self) -> int:
        return self._port

    @property
    def local_ip(self) -> str:
        return self._local_ip

    @property
    def stream_url(self) -> str:
        if not self._is_active:
            return ""
        return f"http://{self._local_ip}:{self._port}"

    @property
    def client_count(self) -> int:
        return self._client_count

    @property
    def resolution(self) -> str:
        return self._resolution

    def _resolve_local_ip(self) -> str:
        """Finds primary LAN IPv4 address (192.168.x.x / 10.x.x.x), fallback to 127.0.0.1."""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            if ip and not ip.startswith("127."):
                return ip
        except Exception:
            pass

        try:
            hostname = socket.gethostname()
            ip = socket.gethostbyname(hostname)
            if ip and not ip.startswith("127."):
                return ip
        except Exception:
            pass

        return "127.0.0.1"

    def _find_available_port(self, preferred: int = 8080) -> int:
        """Finds an available TCP port starting from preferred up to preferred + 20."""
        for p in range(preferred, preferred + 20):
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                    s.bind(("", p))
                    return p
            except OSError:
                continue
        return preferred

    @staticmethod
    def _encode_jpeg(img: QImage, quality: int = 72) -> Optional[bytes]:
        """Encodes a QImage as JPEG bytes."""
        if img is None or img.isNull():
            return None
        try:
            buf = QBuffer()
            buf.open(QIODevice.WriteOnly)
            img.save(buf, "JPEG", quality)
            data = bytes(buf.data())
            buf.close()
            return data or None
        except Exception as e:
            logger.debug(f"JPEG encoding failed: {e}")
            return None

    @staticmethod
    def _capture_wayland_image() -> Optional[QImage]:
        """
        Captures the primary Wayland output via wlr-screencopy, with grim CLI fallback.

        QScreen.grabWindow(0) is a no-op on Wayland clients, so the shell has to
        ask the compositor directly for a frame. Arvit exposes
        zwlr_screencopy_manager_v1 for this. Falls back to the `grim` CLI when
        the compositor does not expose wlr-screencopy-unstable-v1.
        """
        try:
            from src.vitre_screcorder.core.wayland_capture import (
                capture_wayland_pixmap,
                is_wayland_session,
            )
        except Exception as e:
            logger.debug(f"Wayland capture module unavailable: {e}")
            return None

        if not is_wayland_session():
            return None

        try:
            pm = capture_wayland_pixmap(output_index=0, overlay_cursor=False)
            if pm is not None and not pm.isNull():
                return pm.toImage()
        except Exception as e:
            logger.debug(f"Wayland capture failed: {e}")
        return None

    def _capture_screen_frame(self) -> Optional[bytes]:
        """Captures the primary screen frame and returns JPEG bytes."""
        # Wayland: grab the compositor framebuffer instead of QScreen.grabWindow(0).
        if self._use_wayland_capture:
            img = self._capture_wayland_image()
            if img is not None and not img.isNull():
                self._capture_failure_logged = False
                self._last_frame_was_fallback = False
                self._resolution = f"{img.width()}x{img.height()}"
                data = self._encode_jpeg(img)
                if data:
                    return data
            if not self._capture_failure_logged:
                logger.warning(
                    "Wayland screen capture returned no frame; "
                    "check wlr-screencopy support in the compositor."
                )
                self._capture_failure_logged = True
            self._last_frame_was_fallback = True
            return self._generate_fallback_frame()

        app = QApplication.instance()
        if not app:
            self._last_frame_was_fallback = True
            return self._generate_fallback_frame()

        screen = app.primaryScreen()
        if not screen:
            self._last_frame_was_fallback = True
            return self._generate_fallback_frame()

        try:
            pix = screen.grabWindow(0)
            if pix.isNull():
                # grim CLI fallback for X11 / WSLg nested compositors that lack
                # direct Qt screen grab support.
                try:
                    from src.vitre_screcorder.core.wayland_capture import (
                        capture_via_grim,
                    )
                    pix = capture_via_grim()
                    if pix is None or pix.isNull():
                        self._last_frame_was_fallback = True
                        return self._generate_fallback_frame()
                except Exception:
                    self._last_frame_was_fallback = True
                    return self._generate_fallback_frame()

            self._resolution = f"{pix.width()}x{pix.height()}"
            data = self._encode_jpeg(pix.toImage())
            if data:
                self._last_frame_was_fallback = False
                return data
            self._last_frame_was_fallback = True
            return self._generate_fallback_frame()
        except Exception as e:
            logger.debug(f"Screen capture failed: {e}")
            self._last_frame_was_fallback = True
            return self._generate_fallback_frame()

    FALLBACK_JPEG = (
        b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00`\x00`\x00\x00\xff\xdb\x00C\x00\x08\x06\x06"
        b"\x07\x06\x05\x08\x07\x07\x07\t\t\x08\n\x0c\x14\r\x0c\x0b\x0b\x0c\x19\x12\x13\x0f\x14\x1d\x1a"
        b"\x1f\x1e\x1d\x1a\x1c\x1c $.' \",#\x1c\x1c(7),01444\x1f'9=82<.342\xff\xc0\x00\x11\x08\x00\x10"
        b"\x00\x10\x03\x01\"\x00\x02\x11\x01\x03\x11\x01\xff\xc4\x00\x1f\x00\x00\x01\x05\x01\x01\x01"
        b"\x01\x01\x01\x00\x00\x00\x00\x00\x00\x00\x00\x01\x02\x03\x04\x05\x06\x07\x08\t\n\x0b\xff\xda"
        b"\x00\x0c\x03\x01\x00\x02\x11\x03\x11\x00?\x00\xf9\xfe\x8a(\xa0\x0f\xff\xd9"
    )

    def _generate_fallback_frame(self) -> bytes:
        """Generates a synthetic frame for testing or headless environments."""
        w, h = 1280, 720
        self._resolution = f"{w}x{h}"
        app = QApplication.instance()
        if not app:
            return self.FALLBACK_JPEG

        try:
            img = QImage(w, h, QImage.Format_RGB32)
            img.fill(QColor("#0f172a"))
            painter = QPainter(img)
            painter.setPen(QColor("#38bdf8"))
            painter.setFont(QFont("Arial", 28, QFont.Bold))
            painter.drawText(img.rect(), 0x0084, "ArtanOS Vitre • Screen Mirroring")
            painter.setPen(QColor("#94a3b8"))
            painter.setFont(QFont("Arial", 16))
            ts = time.strftime("%Y-%m-%d %H:%M:%S")
            painter.drawText(img.rect().adjusted(0, 80, 0, 0), 0x0084, f"Live Stream Broadcast • {ts}")
            painter.end()

            buf = QBuffer()
            buf.open(QIODevice.WriteOnly)
            img.save(buf, "JPEG", 75)
            data = bytes(buf.data())
            buf.close()
            return data
        except Exception:
            return self.FALLBACK_JPEG

    def _on_capture_tick(self):
        """Timer callback running on the Qt GUI thread."""
        if not self._is_active:
            return

        # Decide capture interval on the GUI thread only (timer owns this thread).
        # Back off to 1 FPS if we've had too many consecutive capture failures,
        # otherwise run at ~30 FPS when viewers are connected, ~1 FPS when idle.
        if self._capture_fail_count >= self._max_consecutive_failures:
            target_interval = 1000
        elif self._client_count > 0:
            target_interval = max(33, self._min_capture_interval_ms)
        else:
            target_interval = 1000

        if self._capture_timer.isActive() and self._capture_timer.interval() != target_interval:
            self._capture_timer.setInterval(target_interval)
        self._capture_interval_ms = target_interval

        # Wayland screencopy performs socket I/O and must not block the UI
        # thread. Run one capture at a time in a short-lived worker thread.
        if self._use_wayland_capture:
            with self._capture_inflight_lock:
                if self._capture_inflight:
                    return
                self._capture_inflight = True
            threading.Thread(
                target=self._capture_worker,
                daemon=True,
                name="VitreMirrorCapture",
            ).start()
            return

        frame = self._capture_screen_frame()
        if frame and not getattr(self, "_last_frame_was_fallback", False):
            self._capture_fail_count = 0
            self._capture_interval_ms = self._normal_capture_interval_ms
            with self._lock:
                self._latest_frame_bytes = frame
        else:
            self._capture_fail_count += 1
            if self._capture_fail_count >= self._max_consecutive_failures:
                logger.warning(
                    f"Screen capture failed {self._capture_fail_count} times in a row; "
                    f"backing off to 1 FPS to protect the capture backend."
                )

    def _capture_worker(self):
        """Captures a Wayland frame off the GUI thread and publishes it."""
        try:
            if not self._is_active:
                return
            frame = self._capture_screen_frame()
            if frame and not getattr(self, "_last_frame_was_fallback", False):
                self._capture_fail_count = 0
                with self._lock:
                    self._latest_frame_bytes = frame
            else:
                self._capture_fail_count += 1
                if self._capture_fail_count >= self._max_consecutive_failures:
                    logger.warning(
                        f"Screen capture failed {self._capture_fail_count} times in a row; "
                        f"backing off to 1 FPS to protect the capture backend."
                    )
        except Exception as e:
            self._capture_fail_count += 1
            logger.debug(f"Mirror capture worker failed: {e}")
        finally:
            with self._capture_inflight_lock:
                self._capture_inflight = False

    def get_latest_frame(self) -> Optional[bytes]:
        """Returns the most recent JPEG frame without touching Qt GUI objects.

        Called from HTTP handler threads; the capture worker/timer is the only
        producer of frames.
        """
        with self._lock:
            return self._latest_frame_bytes

    def _register_client(self):
        self._client_count += 1
        self.clients_changed.emit(self._client_count)
        self._emit_mirror_changed()

    def _unregister_client(self):
        self._client_count = max(0, self._client_count - 1)
        self.clients_changed.emit(self._client_count)
        self._emit_mirror_changed()

    def _emit_mirror_changed(self):
        bus.emit("mirror_changed", {
            "enabled": self._is_active,
            "url": self.stream_url,
            "clients": self._client_count,
            "resolution": self._resolution,
        })

    def start(self, port: int = 8080) -> bool:
        """Starts the screen mirroring server."""
        if self._is_active:
            return True

        self._local_ip = self._resolve_local_ip()
        self._port = self._find_available_port(port)

        try:
            from src.vitre_screcorder.core.wayland_capture import is_wayland_session
            self._use_wayland_capture = is_wayland_session()
        except Exception:
            self._use_wayland_capture = False

        with self._lock:
            self._latest_frame_bytes = None
        self._capture_failure_logged = False

        try:
            server = ReusableThreadingServer(("", self._port), MirrorHTTPHandler)
            server.mirror_service = self  # type: ignore
            self._server = server

            thread = threading.Thread(target=server.serve_forever, daemon=True, name="VitreMirrorServer")
            thread.start()
            self._server_thread = thread

            self._is_active = True

            # Initial capture
            self._on_capture_tick()

            # Start timer (1000ms idle until first viewer connects, then 33ms)
            self._capture_timer.start(1000)

            logger.info(f"Screen mirroring started at {self.stream_url}")
            self.state_changed.emit(True, self.stream_url)
            self._emit_mirror_changed()

            # Dispatch desktop notification
            try:
                from src.vitre_shell.services.notifications import notification_service
                notification_service.notify(
                    app_name="ArtanOS",
                    summary=_("Screen Mirroring"),
                    body=f"{_('Broadcasting to')} {self.stream_url}",
                    icon="screen_mirror",
                    timeout_ms=6000,
                    is_setting_change=False,
                )
            except Exception:
                pass

            return True
        except Exception as e:
            logger.error(f"Failed to start mirror server: {e}", exc_info=True)
            self._is_active = False
            return False

    def stop(self) -> bool:
        """Stops the screen mirroring server."""
        if not self._is_active:
            return True

        self._is_active = False
        self._capture_timer.stop()
        with self._lock:
            self._latest_frame_bytes = None
        self._capture_failure_logged = False

        if self._server:
            try:
                srv = self._server
                self._server = None
                srv.shutdown()
                srv.server_close()
            except Exception as e:
                logger.debug(f"Error shutting down mirror server: {e}")

        self._client_count = 0
        logger.info("Screen mirroring stopped.")
        self.state_changed.emit(False, "")
        self._emit_mirror_changed()

        try:
            from src.vitre_shell.services.notifications import notification_service
            notification_service.notify(
                app_name="ArtanOS",
                summary=_("Screen Mirroring"),
                body=_("Screen broadcast stopped."),
                icon="screen_mirror",
                timeout_ms=4000,
                is_setting_change=False,
            )
        except Exception:
            pass

        return True

    def toggle(self, force_state: Optional[bool] = None) -> bool:
        """Toggles screen mirroring state."""
        target = force_state if force_state is not None else not self._is_active
        if target:
            self.start()
        else:
            self.stop()
        return self._is_active

    def get_web_viewer_html(self) -> str:
        """Returns the complete, responsive HTML5 web viewer page."""
        return """<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>ArtanOS Vitre - Ekran Yayını / Screen Mirror</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      background: #090d16;
      color: #f1f5f9;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Inter", "Ubuntu", sans-serif;
      display: flex;
      flex-direction: column;
      height: 100vh;
      overflow: hidden;
      user-select: none;
    }
    header {
      height: 52px;
      background: rgba(15, 23, 42, 0.90);
      backdrop-filter: blur(20px);
      -webkit-backdrop-filter: blur(20px);
      border-bottom: 1px solid rgba(255, 255, 255, 0.10);
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 0 20px;
      z-index: 10;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 12px;
      font-weight: 700;
      font-size: 14.5px;
      letter-spacing: 0.3px;
    }
    .brand svg {
      width: 24px;
      height: 24px;
      color: #38bdf8;
    }
    .badge {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      background: rgba(16, 185, 129, 0.15);
      border: 1px solid rgba(16, 185, 129, 0.35);
      color: #10b981;
      padding: 4px 10px;
      border-radius: 9999px;
      font-size: 11px;
      font-weight: 700;
      letter-spacing: 0.5px;
    }
    .dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: #10b981;
      box-shadow: 0 0 8px #10b981;
      animation: pulse 1.8s infinite;
    }
    @keyframes pulse {
      0%, 100% { opacity: 1; transform: scale(1); }
      50% { opacity: 0.4; transform: scale(0.85); }
    }
    .actions {
      display: flex;
      align-items: center;
      gap: 10px;
    }
    .btn {
      background: rgba(255, 255, 255, 0.08);
      border: 1px solid rgba(255, 255, 255, 0.14);
      color: #ffffff;
      padding: 6px 14px;
      border-radius: 8px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      transition: all 0.15s ease;
      text-decoration: none;
    }
    .btn:hover {
      background: rgba(255, 255, 255, 0.16);
      border-color: rgba(255, 255, 255, 0.28);
    }
    .btn-primary {
      background: #38bdf8;
      border-color: #38bdf8;
      color: #0f172a;
    }
    .btn-primary:hover {
      background: #7dd3fc;
      border-color: #7dd3fc;
    }
    main {
      flex: 1;
      display: flex;
      align-items: center;
      justify-content: center;
      background: #020617;
      position: relative;
      overflow: hidden;
    }
    #stream-img {
      max-width: 100%;
      max-height: 100%;
      object-fit: contain;
      box-shadow: 0 10px 40px rgba(0, 0, 0, 0.7);
      background: #000;
    }
    footer {
      height: 38px;
      background: rgba(15, 23, 42, 0.90);
      backdrop-filter: blur(20px);
      -webkit-backdrop-filter: blur(20px);
      border-top: 1px solid rgba(255, 255, 255, 0.08);
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 0 20px;
      font-size: 11px;
      color: #94a3b8;
    }
    .info-group {
      display: flex;
      align-items: center;
      gap: 14px;
    }
  </style>
</head>
<body>
  <header>
    <div class="brand">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <rect width="20" height="14" x="2" y="3" rx="2"/>
        <line x1="8" x2="16" y1="21" y2="21" stroke-linecap="round"/>
        <line x1="12" x2="12" y1="17" y2="21"/>
      </svg>
      <span>ArtanOS Vitre</span>
      <span class="badge"><span class="dot"></span>CANLI YAYIN</span>
    </div>
    <div class="actions">
      <a class="btn" href="/snapshot.jpg" download="artan-screenshot.jpg" title="Anlık Ekran Görüntüsü İndir">
        <span>Fotoğraf Al</span>
      </a>
      <button class="btn btn-primary" id="btn-fullscreen" onclick="toggleFullscreen()">
        <span>Tam Ekran</span>
      </button>
    </div>
  </header>
  <main id="main-container">
    <img id="stream-img" src="/stream.mjpg" alt="ArtanOS Canlı Ekran Yayını">
  </main>
  <footer>
    <div class="info-group">
      <span id="res-label">Çözünürlük: Bağlanıyor...</span>
      <span>•</span>
      <span>Protokol: MJPEG / HTTP</span>
    </div>
    <div class="info-group">
      <span id="fps-label">30 FPS</span>
      <span>•</span>
      <span id="clients-label">Düşük Gecikme</span>
    </div>
  </footer>
  <script>
    function toggleFullscreen() {
      const elem = document.documentElement;
      if (!document.fullscreenElement) {
        if (elem.requestFullscreen) elem.requestFullscreen();
        else if (elem.webkitRequestFullscreen) elem.webkitRequestFullscreen();
      } else {
        if (document.exitFullscreen) document.exitFullscreen();
      }
    }
    async function updateStatus() {
      try {
        const res = await fetch('/api/status');
        if (res.ok) {
          const data = await res.json();
          if (data.resolution) document.getElementById('res-label').innerText = 'Çözünürlük: ' + data.resolution;
          if (data.clients !== undefined) document.getElementById('clients-label').innerText = 'İzleyici: ' + data.clients;
        }
      } catch (e) {}
    }
    setInterval(updateStatus, 3000);
    updateStatus();
  </script>
</body>
</html>
"""


# Singleton instance
mirror_service = MirrorService()
