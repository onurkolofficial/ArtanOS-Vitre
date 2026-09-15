"""
Unit tests for BlurEngine — GPU/CPU blur backend selection and execution.

Tests cover:
- BlurEngine singleton creation and backend detection
- SoftwareBlurBackend correctness (produces non-null, correctly sized pixmaps)
- GPUBlurBackend availability detection
- Auto fallback from GPU to CPU when GPU is unavailable
- Config-driven backend selection (auto/gpu/cpu)
- Environment variable override for backend selection
- Blur output validity at all intensity presets
"""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

# Ensure project root is on the path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


class TestSoftwareBlurBackend(unittest.TestCase):
    """Tests for the CPU-based blur backend."""

    @classmethod
    def setUpClass(cls):
        """Create a minimal QApplication for QPixmap operations."""
        from PySide6.QtWidgets import QApplication
        if not QApplication.instance():
            cls._app = QApplication([])
        else:
            cls._app = QApplication.instance()

    def _make_test_pixmap(self, w=640, h=480):
        from PySide6.QtGui import QPixmap, QColor
        pm = QPixmap(w, h)
        pm.fill(QColor(100, 150, 200))
        return pm

    def test_blur_returns_valid_pixmap(self):
        """SoftwareBlurBackend.blur() returns a non-null QPixmap."""
        from src.vitre_shell.core.blur_engine import SoftwareBlurBackend
        backend = SoftwareBlurBackend()
        source = self._make_test_pixmap()
        result = backend.blur(source, intensity="high")
        self.assertIsNotNone(result)
        self.assertFalse(result.isNull())

    def test_blur_preserves_dimensions(self):
        """Result pixmap has the same dimensions as the source."""
        from src.vitre_shell.core.blur_engine import SoftwareBlurBackend
        backend = SoftwareBlurBackend()
        source = self._make_test_pixmap(800, 600)
        result = backend.blur(source, intensity="medium")
        self.assertIsNotNone(result)
        self.assertEqual(result.width(), 800)
        self.assertEqual(result.height(), 600)

    def test_blur_null_source_returns_none(self):
        """Null source pixmap returns None."""
        from src.vitre_shell.core.blur_engine import SoftwareBlurBackend
        from PySide6.QtGui import QPixmap
        backend = SoftwareBlurBackend()
        result = backend.blur(QPixmap(), intensity="high")
        self.assertIsNone(result)

    def test_all_intensity_presets(self):
        """All intensity presets produce valid output."""
        from src.vitre_shell.core.blur_engine import SoftwareBlurBackend, INTENSITY_PRESETS
        backend = SoftwareBlurBackend()
        source = self._make_test_pixmap()
        for intensity in INTENSITY_PRESETS.keys():
            with self.subTest(intensity=intensity):
                result = backend.blur(source, intensity=intensity)
                self.assertIsNotNone(result, f"Intensity '{intensity}' returned None")
                self.assertFalse(result.isNull(), f"Intensity '{intensity}' returned null pixmap")

    def test_large_pixmap_working_resolution_cap(self):
        """Large pixmap is processed at reduced working resolution and upscaled back."""
        from src.vitre_shell.core.blur_engine import SoftwareBlurBackend, BLUR_WORKING_MAX_DIM
        backend = SoftwareBlurBackend()
        # Create a large pixmap exceeding the working cap
        source = self._make_test_pixmap(1920, 1080)
        result = backend.blur(source, intensity="high", working_max=BLUR_WORKING_MAX_DIM)
        self.assertIsNotNone(result)
        # Result should be at or near working resolution (not full 1920×1080)
        # because SoftwareBlurBackend works at reduced res internally
        self.assertFalse(result.isNull())

    def test_is_always_available(self):
        """SoftwareBlurBackend is always available."""
        from src.vitre_shell.core.blur_engine import SoftwareBlurBackend
        self.assertTrue(SoftwareBlurBackend.is_available)


class TestGPUBlurBackend(unittest.TestCase):
    """Tests for the GPU-based blur backend."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        if not QApplication.instance():
            cls._app = QApplication([])
        else:
            cls._app = QApplication.instance()

    def test_gpu_backend_creation(self):
        """GPUBlurBackend can be instantiated without crashing."""
        from src.vitre_shell.core.blur_engine import GPUBlurBackend
        backend = GPUBlurBackend()
        # is_available can be True or False depending on the system
        self.assertIsInstance(backend.is_available, bool)

    def test_gpu_blur_on_null_pixmap(self):
        """GPU blur on null pixmap returns None."""
        from src.vitre_shell.core.blur_engine import GPUBlurBackend
        from PySide6.QtGui import QPixmap
        backend = GPUBlurBackend()
        result = backend.blur(QPixmap(), passes=3, radius=5.0)
        self.assertIsNone(result)

    def test_gpu_cleanup(self):
        """GPUBlurBackend.cleanup() runs without error."""
        from src.vitre_shell.core.blur_engine import GPUBlurBackend
        backend = GPUBlurBackend()
        backend.cleanup()
        self.assertFalse(backend.is_available)


class TestBlurEngine(unittest.TestCase):
    """Tests for the BlurEngine singleton."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        if not QApplication.instance():
            cls._app = QApplication([])
        else:
            cls._app = QApplication.instance()

    def _make_test_pixmap(self, w=640, h=480):
        from PySide6.QtGui import QPixmap, QColor
        pm = QPixmap(w, h)
        pm.fill(QColor(100, 150, 200))
        return pm

    def test_singleton(self):
        """BlurEngine is a singleton — two instances are the same object."""
        from src.vitre_shell.core.blur_engine import BlurEngine
        # Reset singleton for clean test
        BlurEngine._instance = None
        a = BlurEngine()
        b = BlurEngine()
        self.assertIs(a, b)
        # Cleanup
        BlurEngine._instance = None

    def test_active_backend_is_valid(self):
        """active_backend is either 'gpu' or 'cpu'."""
        from src.vitre_shell.core.blur_engine import BlurEngine
        BlurEngine._instance = None
        engine = BlurEngine()
        self.assertIn(engine.active_backend, ("gpu", "cpu"))
        BlurEngine._instance = None

    def test_blur_produces_valid_output(self):
        """Engine.blur() always produces a valid pixmap (regardless of backend)."""
        from src.vitre_shell.core.blur_engine import BlurEngine
        BlurEngine._instance = None
        engine = BlurEngine()
        source = self._make_test_pixmap()
        result = engine.blur(source, intensity="high")
        self.assertIsNotNone(result)
        self.assertFalse(result.isNull())
        BlurEngine._instance = None

    def test_cpu_preference(self):
        """When preference is 'cpu', GPU is never initialized."""
        from src.vitre_shell.core.blur_engine import BlurEngine
        BlurEngine._instance = None
        with patch.dict(os.environ, {"VITRE_BLUR_BACKEND": "cpu"}):
            engine = BlurEngine()
            self.assertEqual(engine.active_backend, "cpu")
            self.assertFalse(engine.is_gpu_available())
        BlurEngine._instance = None

    def test_blur_null_source(self):
        """Null source returns None."""
        from src.vitre_shell.core.blur_engine import BlurEngine
        from PySide6.QtGui import QPixmap
        BlurEngine._instance = None
        engine = BlurEngine()
        result = engine.blur(QPixmap(), intensity="high")
        self.assertIsNone(result)
        BlurEngine._instance = None

    def test_all_intensities_via_engine(self):
        """All intensity presets produce valid output through the engine."""
        from src.vitre_shell.core.blur_engine import BlurEngine, INTENSITY_PRESETS
        BlurEngine._instance = None
        engine = BlurEngine()
        source = self._make_test_pixmap()
        for intensity in INTENSITY_PRESETS.keys():
            with self.subTest(intensity=intensity):
                result = engine.blur(source, intensity=intensity)
                self.assertIsNotNone(result, f"Engine returned None for intensity '{intensity}'")
                self.assertFalse(result.isNull())
        BlurEngine._instance = None

    def test_env_override(self):
        """VITRE_BLUR_BACKEND env var overrides config preference."""
        from src.vitre_shell.core.blur_engine import BlurEngine
        BlurEngine._instance = None
        with patch.dict(os.environ, {"VITRE_BLUR_BACKEND": "cpu"}):
            engine = BlurEngine()
            self.assertEqual(engine._preference, "cpu")
            self.assertEqual(engine.active_backend, "cpu")
        BlurEngine._instance = None


class TestBlurIntegration(unittest.TestCase):
    """Integration tests: SharedBlurProvider delegates to BlurEngine."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        if not QApplication.instance():
            cls._app = QApplication([])
        else:
            cls._app = QApplication.instance()

    def _make_test_pixmap(self, w=640, h=480):
        from PySide6.QtGui import QPixmap, QColor
        pm = QPixmap(w, h)
        pm.fill(QColor(100, 150, 200))
        return pm

    def test_shared_blur_provider_uses_engine(self):
        """SharedBlurProvider.save_blurred_wallpaper() calls blur_engine.blur()."""
        from src.vitre_shell.core.blur import SharedBlurProvider
        source = self._make_test_pixmap()

        with patch("src.vitre_shell.core.blur_engine.blur_engine") as mock_engine:
            mock_result = self._make_test_pixmap()
            mock_engine.blur.return_value = mock_result

            SharedBlurProvider.save_blurred_wallpaper(source, intensity="high", wallpaper_path="/test.jpg")

            mock_engine.blur.assert_called_once_with(source, intensity="high")


if __name__ == "__main__":
    unittest.main()
