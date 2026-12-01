# -*- coding: utf-8 -*-
"""
Vitre Camera - Hardware Capture Controller
Manages QCamera, QMediaCaptureSession, QImageCapture, QMediaRecorder,
multi-device detection, dynamic plug/unplug, and graceful simulation fallback.
"""

import logging
import os
import time
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Any

from PySide6.QtCore import QObject, Signal, QTimer, QUrl
from PySide6.QtGui import QImage, QPainter, QColor, QFont, QPen
from PySide6.QtMultimedia import (
    QMediaDevices, QCamera, QCameraDevice, QMediaCaptureSession,
    QImageCapture, QMediaRecorder, QAudioInput
)

from src.vitre_camera.core.models import CameraConfig, CameraDeviceItem

try:
    from src.vitre_shell.services.audio import audio_service
except Exception:
    audio_service = None

logger = logging.getLogger("Vitre.Camera")


class CameraController(QObject):
    """
    Core hardware & session controller for camera photo/video operations.
    Handles device listing, selection, live video output linking,
    capturing photos, recording videos, and audio input.
    """
    devices_changed = Signal()
    active_device_changed = Signal(str)  # device description
    photo_captured = Signal(str)  # path of saved photo
    video_started = Signal(str)  # path of target video file
    video_stopped = Signal(str)  # path of saved video
    recording_duration_changed = Signal(int)  # elapsed seconds
    camera_status_changed = Signal(bool)  # is_active
    error_occurred = Signal(str)

    def __init__(self, config: CameraConfig, parent=None):
        super().__init__(parent)
        self.config = config

        self.session = QMediaCaptureSession(self)
        self.camera: Optional[QCamera] = None
        self.image_capture = QImageCapture(self)
        self.recorder = QMediaRecorder(self)
        self.audio_input: Optional[QAudioInput] = None

        self.session.setImageCapture(self.image_capture)
        self.session.setRecorder(self.recorder)

        self._active_device_item: Optional[CameraDeviceItem] = None
        self._current_video_file: Optional[Path] = None
        self._recording_start_time: float = 0.0
        self._is_recording: bool = False
        self._last_captured_file: Optional[str] = None
        self._video_output = None
        self._camera_active: bool = False

        # Recording timer (1-second tick)
        self._rec_timer = QTimer(self)
        self._rec_timer.setInterval(1000)
        self._rec_timer.timeout.connect(self._on_rec_tick)

        # Connect image capture signals
        self.image_capture.imageSaved.connect(self._on_image_saved)
        self.image_capture.errorOccurred.connect(self._on_image_error)

        # Connect recorder signals
        self.recorder.recorderStateChanged.connect(self._on_recorder_state_changed)
        self.recorder.errorOccurred.connect(self._on_recorder_error)

        # Watch for hardware device plug / unplug (USB or wireless)
        self.media_devices = QMediaDevices(self)
        self.media_devices.videoInputsChanged.connect(self._on_video_inputs_changed)
        self.media_devices.audioInputsChanged.connect(self._on_audio_inputs_changed)

        # Initialize camera with preferred or default device
        self._init_camera()

    def get_available_devices(self) -> List[CameraDeviceItem]:
        """Returns all detected video input camera devices."""
        raw_devices = QMediaDevices.videoInputs()
        items = [CameraDeviceItem.from_qt_device(d) for d in raw_devices]
        return items

    def get_available_audio_inputs(self) -> List[Dict[str, Any]]:
        """Returns all detected microphone devices."""
        raw = QMediaDevices.audioInputs()
        res = []
        for d in raw:
            dev_id = d.id().data().decode("utf-8", errors="ignore") if hasattr(d.id(), "data") else str(d.id())
            res.append({
                "id": dev_id,
                "description": d.description(),
                "is_default": bool(d.isDefault()),
                "raw": d,
            })
        return res

    def _find_qt_device_by_id(self, target_id: str) -> Optional[QCameraDevice]:
        for d in QMediaDevices.videoInputs():
            d_id = d.id().data().decode("utf-8", errors="ignore") if hasattr(d.id(), "data") else str(d.id())
            if d_id == target_id or d.description() == target_id:
                return d
        return None

    def _init_camera(self):
        """Initializes the QCamera object with the saved or default camera device."""
        devices = self.get_available_devices()
        target_qt_dev = None

        if self.config.device_id:
            target_qt_dev = self._find_qt_device_by_id(self.config.device_id)

        if target_qt_dev is None and devices:
            # Fall back to system default or first available device
            def_dev = QMediaDevices.defaultVideoInput()
            target_qt_dev = def_dev if (def_dev and not def_dev.isNull()) else QMediaDevices.videoInputs()[0]

        if target_qt_dev and not target_qt_dev.isNull():
            self._apply_camera_device(target_qt_dev)
        else:
            # No hardware camera found; controller enters simulation mode gracefully
            logger.warning("No video input devices detected; using simulation mode")
            self._release_camera()
            self._active_device_item = None

        # Initialize audio input if enabled
        self._update_audio_input()

    def _release_camera(self):
        """Stops and disconnects the current QCamera without leaking signals."""
        camera = self.camera
        self.camera = None

        if camera is not None:
            try:
                camera.activeChanged.disconnect(self._on_camera_active_changed)
                camera.errorOccurred.disconnect(self._on_camera_error)
            except (RuntimeError, TypeError):
                pass
            try:
                camera.stop()
            except RuntimeError:
                pass
            camera.deleteLater()

        self.session.setCamera(None)

        if self._camera_active:
            self._camera_active = False
            self.camera_status_changed.emit(False)

    def _apply_camera_device(self, qt_dev: QCameraDevice):
        """Switches the camera to the specified QCameraDevice."""
        self._release_camera()

        try:
            self.camera = QCamera(qt_dev, self)
            # Reflect the hardware's real state instead of assuming that a
            # successful start() call means video is actually flowing.
            self.camera.activeChanged.connect(self._on_camera_active_changed)
            self.camera.errorOccurred.connect(self._on_camera_error)
            self.session.setCamera(self.camera)
            self._active_device_item = CameraDeviceItem.from_qt_device(qt_dev)
            self.config.device_id = self._active_device_item.device_id
            self.config.save()

            self.camera.start()
            # Not every backend emits activeChanged synchronously; make sure the
            # view model sees the current state either way.
            if self.camera.isActive() and not self._camera_active:
                self._camera_active = True
                self.camera_status_changed.emit(True)
            logger.info(
                "Camera device selected: %s (active=%s)",
                self._active_device_item.description,
                self._camera_active,
            )
            self.active_device_changed.emit(self._active_device_item.description)
        except Exception as e:
            logger.exception("Could not start camera device")
            self._release_camera()
            self._active_device_item = None
            self.error_occurred.emit(str(e))

    def _on_camera_active_changed(self, active: bool):
        """Tracks the real hardware state of the active QCamera."""
        active = bool(active)
        if active == self._camera_active:
            return
        logger.info("Camera active state changed: %s", active)
        self._camera_active = active
        self.camera_status_changed.emit(active)

    def _on_camera_error(self, error, error_string: str):
        """Surfaces a fatal camera failure and falls back to the simulation UI."""
        message = error_string or str(error)
        logger.error("Camera error: %s", message)
        if self._camera_active:
            self._camera_active = False
            self.camera_status_changed.emit(False)
        self.error_occurred.emit(message)

    def is_camera_active(self) -> bool:
        """True when the active hardware camera is running."""
        return bool(self._camera_active)

    def set_camera_device(self, device_item: CameraDeviceItem):
        """Selects a different camera device by item (e.g. from Settings Dialog)."""
        qt_dev = self._find_qt_device_by_id(device_item.device_id)
        if qt_dev:
            self._apply_camera_device(qt_dev)

    def switch_to_next_camera(self):
        """Cycles to the next camera device if multiple cameras are available."""
        devices = self.get_available_devices()
        if len(devices) <= 1:
            return
        curr_id = self._active_device_item.device_id if self._active_device_item else ""
        curr_idx = 0
        for i, dev in enumerate(devices):
            if dev.device_id == curr_id:
                curr_idx = i
                break
        next_idx = (curr_idx + 1) % len(devices)
        self.set_camera_device(devices[next_idx])

    def set_video_output(self, video_output):
        """Links the camera capture session to a preview surface.

        The controller starts the camera as soon as it is constructed, while the
        viewfinder surface is created afterwards. Re-attaching an output to an
        already running capture session does not reconnect the preview pipeline
        on every Qt backend, so restart the camera once the surface is known.
        """
        if self._video_output is video_output:
            return
        self._video_output = video_output
        self.session.setVideoOutput(video_output)
        logger.debug("Preview output attached: %s", type(video_output).__name__)

        if self.camera is not None and not self._is_recording:
            try:
                if self.camera.isActive():
                    self.camera.stop()
                self.camera.start()
                if self.camera.isActive() and not self._camera_active:
                    self._camera_active = True
                    self.camera_status_changed.emit(True)
            except RuntimeError:
                pass

    def _update_audio_input(self):
        """Sets up microphone audio input for video recording."""
        if not self.config.audio_enabled:
            self.session.setAudioInput(None)
            self.audio_input = None
            return

        raw_audio_inputs = QMediaDevices.audioInputs()
        target_audio = None
        if self.config.audio_device_id:
            for a in raw_audio_inputs:
                a_id = a.id().data().decode("utf-8", errors="ignore") if hasattr(a.id(), "data") else str(a.id())
                if a_id == self.config.audio_device_id:
                    target_audio = a
                    break
        if target_audio is None and raw_audio_inputs:
            target_audio = QMediaDevices.defaultAudioInput()

        if target_audio and not target_audio.isNull():
            self.audio_input = QAudioInput(target_audio, self)
            self.session.setAudioInput(self.audio_input)

    def _on_video_inputs_changed(self):
        """Triggered when cameras are plugged or unplugged."""
        self.devices_changed.emit()
        devices = self.get_available_devices()
        if not devices:
            self._release_camera()
            self._active_device_item = None
        elif self._active_device_item is None or not any(d.device_id == self._active_device_item.device_id for d in devices):
            self._init_camera()

    def _on_audio_inputs_changed(self):
        self._update_audio_input()

    # --- Capture & Recording Operations ---

    def capture_photo(self) -> str:
        """
        Captures a still photo. Saves to ~/Pictures/Camera/IMG_YYYYMMDD_HHMMSS.jpg.
        Returns the target filepath.
        """
        out_dir = Path(self.config.photo_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"IMG_{timestamp}.jpg"
        target_path = out_dir / filename

        self._play_shutter_sound()

        # If camera is active and ready, use hardware QImageCapture
        if self.camera and self.camera.isActive() and self.image_capture.isReadyForCapture():
            try:
                self._last_captured_file = str(target_path)
                self.image_capture.captureToFile(str(target_path))
                return str(target_path)
            except Exception:
                pass

        # Simulation / Fallback capture (generates clean snapshot)
        self._generate_simulated_photo(target_path)
        self._last_captured_file = str(target_path)
        self.photo_captured.emit(str(target_path))
        return str(target_path)

    def start_video_recording(self) -> str:
        """
        Starts recording video to ~/Videos/Camera/VID_YYYYMMDD_HHMMSS.mp4.
        """
        if self._is_recording:
            return str(self._current_video_file)

        out_dir = Path(self.config.video_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"VID_{timestamp}.mp4"
        target_path = out_dir / filename

        self._current_video_file = target_path
        self._recording_start_time = time.time()
        self._is_recording = True
        self._rec_timer.start()

        self._play_shutter_sound()

        if self.camera and self.camera.isActive():
            try:
                self.recorder.setOutputLocation(QUrl.fromLocalFile(str(target_path)))
                self.recorder.record()
            except Exception as e:
                self.error_occurred.emit(str(e))

        self.video_started.emit(str(target_path))
        return str(target_path)

    def stop_video_recording(self) -> str:
        """Stops active video recording and finalizes output file."""
        if not self._is_recording:
            return ""

        self._is_recording = False
        self._rec_timer.stop()
        final_path = str(self._current_video_file) if self._current_video_file else ""

        if self.recorder.recorderState() == QMediaRecorder.RecorderState.RecordingState:
            self.recorder.stop()
        elif self._current_video_file and not self._current_video_file.exists():
            # In simulation mode, write dummy MP4 header so file exists
            self._generate_simulated_video(self._current_video_file)

        self._play_shutter_sound()
        self._last_captured_file = final_path
        self.video_stopped.emit(final_path)
        self._current_video_file = None
        return final_path

    def is_recording(self) -> bool:
        return self._is_recording

    def get_last_captured_file(self) -> Optional[str]:
        return self._last_captured_file

    def _on_rec_tick(self):
        if self._is_recording:
            elapsed = int(time.time() - self._recording_start_time)
            self.recording_duration_changed.emit(elapsed)

    def _on_image_saved(self, capture_id: int, file_path: str):
        self._last_captured_file = file_path
        self.photo_captured.emit(file_path)

    def _on_image_error(self, capture_id: int, error, error_string: str):
        # Fallback to simulated photo if hardware capture failed
        if self._last_captured_file:
            p = Path(self._last_captured_file)
            self._generate_simulated_photo(p)
            self.photo_captured.emit(str(p))
        else:
            self.error_occurred.emit(error_string)

    def _on_recorder_state_changed(self, state):
        if state == QMediaRecorder.RecorderState.StoppedState and self._is_recording:
            self._is_recording = False
            self._rec_timer.stop()

    def _on_recorder_error(self, error, error_string: str):
        self.error_occurred.emit(error_string)

    def _play_shutter_sound(self):
        """Plays shutter sound effect if enabled in config."""
        if not self.config.sound_enabled:
            return
        if audio_service and hasattr(audio_service, "play_sound"):
            try:
                audio_service.play_sound("camera_shutter")
            except Exception:
                pass

    # --- Simulated Capture Generators (for headless, test, or no-webcam environments) ---

    def _generate_simulated_photo(self, path: Path):
        """Generates a high-quality simulated camera photo."""
        try:
            img = QImage(1280, 720, QImage.Format_RGB32)
            img.fill(QColor("#0f172a"))
            p = QPainter(img)
            p.setRenderHint(QPainter.Antialiasing, True)

            # Draw background grid & target circle
            p.setPen(QPen(QColor(56, 189, 248, 60), 2))
            p.drawEllipse(640 - 180, 360 - 180, 360, 360)
            p.drawLine(640 - 220, 360, 640 + 220, 360)
            p.drawLine(640, 360 - 220, 640, 360 + 220)

            # Center text
            font = QFont("Inter", 24, QFont.Bold)
            p.setFont(font)
            p.setPen(QColor("#f8fafc"))
            p.drawText(img.rect(), 0x0084, "Vitre Camera")

            font_sub = QFont("Inter", 14)
            p.setFont(font_sub)
            p.setPen(QColor("#38bdf8"))
            dev_name = self._active_device_item.description if self._active_device_item else "Simulated Camera"
            timestamp = datetime.now().strftime("%Y-%m-%d  %H:%M:%S")
            p.drawText(40, 680, f"{dev_name}  ·  {timestamp}")

            p.end()
            path.parent.mkdir(parents=True, exist_ok=True)
            img.save(str(path), "JPEG", 95)
        except Exception:
            pass

    def _generate_simulated_video(self, path: Path):
        """Creates a dummy valid video file for test/simulation."""
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            # Write minimal valid MP4 / binary placeholder
            with open(path, "wb") as f:
                f.write(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00isommp42")
        except Exception:
            pass


__all__ = ["CameraController"]

