# -*- coding: utf-8 -*-
"""
Vitre Drivers - Drivers Controller
Orchestrates hardware driver detection, GPU telemetry polling, and package operations.
Decouples backend logic from view rendering.
"""

from typing import List, Dict, Optional, Any
from PySide6.QtCore import QObject, Signal, QTimer

from src.vitre_drivers.core.driver_detector import DriverDetector, DriverEntry
from src.vitre_drivers.core.gpu_info import GpuInfoProvider, GpuLiveInfo, GpuVendor
from src.vitre_drivers.core.operations import OperationWorker, OperationResult, DriverOperations


class DriversController(QObject):
    """
    Central controller managing driver inventory, background operations, and GPU monitoring.
    """
    drivers_loaded = Signal(list)
    gpu_updated = Signal(object)
    stats_updated = Signal(dict)
    operation_started = Signal(str, str)     # action, package
    operation_progress = Signal(int, str)    # percent, status
    operation_log = Signal(str)              # terminal output line
    operation_finished = Signal(object)      # OperationResult

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.detector = DriverDetector()
        self.gpu_provider = GpuInfoProvider()
        self.entries: List[DriverEntry] = []
        self._op_worker: Optional[OperationWorker] = None
        self._current_gpu_info: Optional[GpuLiveInfo] = None

        # GPU live polling timer (1.5 seconds)
        self._gpu_timer = QTimer(self)
        self._gpu_timer.setInterval(1500)
        self._gpu_timer.timeout.connect(self.poll_gpu)

    def start(self):
        """Starts background monitoring and triggers initial driver scan."""
        self.refresh_drivers()
        self.start_gpu_polling()

    def cleanup(self):
        """Stops timers and halts active workers safely."""
        self.stop_gpu_polling()
        if self._op_worker and self._op_worker.isRunning():
            try:
                self._op_worker.cancel()
                self._op_worker.wait(1000)
            except Exception:
                pass
            self._op_worker = None

    def start_gpu_polling(self):
        if not self._gpu_timer.isActive():
            self._gpu_timer.start()

    def stop_gpu_polling(self):
        if self._gpu_timer.isActive():
            self._gpu_timer.stop()

    def refresh_drivers(self, force: bool = False):
        """Scans hardware and updates driver inventory."""
        self.entries = self.detector.detect_all(force=force)
        self.drivers_loaded.emit(self.entries)
        self.stats_updated.emit(self.get_stats())

    def poll_gpu(self):
        """Fetches live GPU telemetry and emits update."""
        try:
            info = self.gpu_provider.get_info()
            self._current_gpu_info = info
            self.gpu_updated.emit(info)
        except Exception:
            pass

    def get_entries_by_category(self, category: str) -> List[DriverEntry]:
        """Returns drivers matching the specified category."""
        if not category or category == "overview":
            return self.entries
        return [e for e in self.entries if getattr(e, "category", "") == category]

    def get_stats(self) -> Dict[str, Any]:
        """Calculates dashboard summary counts."""
        total = len(self.entries)
        active = sum(1 for e in self.entries if getattr(e, "status", "") == "active")
        updates = sum(1 for e in self.entries if getattr(e, "status", "") == "update_available")
        missing = sum(1 for e in self.entries if getattr(e, "status", "") in ("missing", "error"))

        # Vendor breakdown
        vendors = {}
        for e in self.entries:
            v = getattr(e, "vendor", "other")
            vendors[v] = vendors.get(v, 0) + 1

        # Category counts
        category_counts = {}
        for e in self.entries:
            cat = getattr(e, "category", "other")
            category_counts[cat] = category_counts.get(cat, 0) + 1

        return {
            "total": total,
            "active": active,
            "updates": updates,
            "missing": missing,
            "vendors": vendors,
            "categories": category_counts,
        }

    def is_operation_running(self) -> bool:
        return self._op_worker is not None and self._op_worker.isRunning()

    def run_operation(self, package: str, action: str):
        """Starts an asynchronous package installation, removal, or update."""
        if self.is_operation_running():
            return False

        self._op_worker = OperationWorker(package=package, action=action)
        self._op_worker.progress.connect(self.operation_progress.emit)
        self._op_worker.log_line.connect(self.operation_log.emit)
        self._op_worker.finished.connect(self._on_operation_completed)

        self.operation_started.emit(action, package)
        self._op_worker.start()
        return True

    def _on_operation_completed(self, result: OperationResult):
        self.operation_finished.emit(result)
        self._op_worker = None
        # Auto-refresh drivers on success
        if result.success:
            QTimer.singleShot(600, lambda: self.refresh_drivers(force=True))

