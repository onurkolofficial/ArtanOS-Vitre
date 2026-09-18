"""
Vitre Shell — GPU-Accelerated Blur Engine

Provides hardware-accelerated (GPU) and software (CPU) blur backends
for generating frosted glass wallpaper backdrops. The engine is a
singleton that auto-detects GPU availability and falls back gracefully.

GPU backend uses QOffscreenSurface + QOpenGLContext with a 13-tap
separable Gaussian blur shader (ported from Arvit compositor blur.c).

Usage:
    from src.vitre_shell.core.blur_engine import blur_engine
    blurred = blur_engine.blur(source_pixmap, intensity="high")
"""

import os
import sys
import time
import logging
from typing import Optional

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QPixmap, QImage, QSurfaceFormat, QOpenGLContext, QOffscreenSurface

logger = logging.getLogger("Artan Linux.BlurEngine")

# Working resolution cap — blur destroys detail, so we work at reduced
# resolution and upscale the result.  This keeps GPU memory and
# bandwidth usage low without any visible quality difference.
BLUR_WORKING_MAX_DIM = 960

# Intensity presets: maps config value → (gpu_passes, gpu_radius, cpu_steps)
# cpu_steps mirrors the existing downscale/upscale logic from main.py and blur.py
INTENSITY_PRESETS = {
    "low":       {"gpu_passes": 1, "gpu_radius": 3.0,
                  "cpu_steps": [(16, 12), (8, 6)]},
    "medium":    {"gpu_passes": 2, "gpu_radius": 4.0,
                  "cpu_steps": [(16, 12), (8, 8), (4, 4)]},
    "high":      {"gpu_passes": 3, "gpu_radius": 5.0,
                  "cpu_steps": [(32, 24), (16, 12), (8, 8), (4, 4)]},
    "very_high": {"gpu_passes": 4, "gpu_radius": 7.0,
                  "cpu_steps": [(32, 24), (16, 12), (8, 6), (4, 3), (2, 2)]},
    "ultra":     {"gpu_passes": 6, "gpu_radius": 10.0,
                  "cpu_steps": [(64, 48), (32, 24), (16, 12), (8, 8), (4, 4), (2, 2)]},
}

# ──────────────────────────────────────────────────────────────────────
# GLSL Shader Sources (ported from arvit/blur.c — same 13-tap weights)
# ──────────────────────────────────────────────────────────────────────
_BLUR_VERT_SRC = """
attribute vec2 a_position;
attribute vec2 a_texcoord;
varying vec2 v_texcoord;
void main() {
    gl_Position = vec4(a_position, 0.0, 1.0);
    v_texcoord = a_texcoord;
}
"""

_BLUR_FRAG_SRC = """
#ifdef GL_ES
precision mediump float;
#endif
uniform sampler2D u_texture;
uniform vec2 u_direction;
uniform vec2 u_texel_size;
varying vec2 v_texcoord;
void main() {
    vec4 sum = vec4(0.0);
    // 13-tap Gaussian kernel (sigma ~ 3.0) — identical to Arvit blur.c
    float w0 = 0.196482;
    float w1 = 0.174513;
    float w2 = 0.120985;
    float w3 = 0.065426;
    float w4 = 0.027959;
    float w5 = 0.009375;
    float w6 = 0.002428;
    vec2 uv = v_texcoord;
    sum += texture2D(u_texture, uv) * w0;
    vec2 off1 = u_direction * 1.0 * u_texel_size;
    sum += texture2D(u_texture, uv + off1) * w1;
    sum += texture2D(u_texture, uv - off1) * w1;
    vec2 off2 = u_direction * 2.0 * u_texel_size;
    sum += texture2D(u_texture, uv + off2) * w2;
    sum += texture2D(u_texture, uv - off2) * w2;
    vec2 off3 = u_direction * 3.0 * u_texel_size;
    sum += texture2D(u_texture, uv + off3) * w3;
    sum += texture2D(u_texture, uv - off3) * w3;
    vec2 off4 = u_direction * 4.0 * u_texel_size;
    sum += texture2D(u_texture, uv + off4) * w4;
    sum += texture2D(u_texture, uv - off4) * w4;
    vec2 off5 = u_direction * 5.0 * u_texel_size;
    sum += texture2D(u_texture, uv + off5) * w5;
    sum += texture2D(u_texture, uv - off5) * w5;
    vec2 off6 = u_direction * 6.0 * u_texel_size;
    sum += texture2D(u_texture, uv + off6) * w6;
    sum += texture2D(u_texture, uv - off6) * w6;
    gl_FragColor = sum;
}
"""


# ──────────────────────────────────────────────────────────────────────
# GPU Backend
# ──────────────────────────────────────────────────────────────────────

class GPUBlurBackend:
    """GLES2/OpenGL GPU blur using QOffscreenSurface + FBO ping-pong.

    Performs multi-pass separable Gaussian blur entirely on the GPU.
    Falls back gracefully: if context creation fails, ``is_available``
    remains False and all public methods return None.
    """

    def __init__(self):
        self.is_available: bool = False
        self._ctx: Optional[QOpenGLContext] = None
        self._surface: Optional[QOffscreenSurface] = None
        self._gl = None  # OpenGL functions
        self._program = None
        self._tex_loc = -1
        self._dir_loc = -1
        self._texel_loc = -1
        self._quad_vbo = None
        self._fbo_a = None
        self._fbo_b = None
        self._fbo_size = (0, 0)
        self._initialized_pipeline = False

        from PySide6.QtCore import QCoreApplication
        if QCoreApplication.instance() is not None:
            self._try_create_context()

    def _try_create_context(self):
        """Attempts to create an offscreen OpenGL context."""
        if self.is_available:
            return
        from PySide6.QtCore import QCoreApplication
        if QCoreApplication.instance() is None:
            return
        try:
            fmt = QSurfaceFormat()
            fmt.setRenderableType(QSurfaceFormat.RenderableType.OpenGLES)
            fmt.setMajorVersion(2)
            fmt.setMinorVersion(0)

            ctx = QOpenGLContext()
            ctx.setFormat(fmt)
            if not ctx.create():
                # Try desktop OpenGL as fallback
                fmt2 = QSurfaceFormat()
                fmt2.setRenderableType(QSurfaceFormat.RenderableType.OpenGL)
                fmt2.setMajorVersion(3)
                fmt2.setMinorVersion(0)
                ctx = QOpenGLContext()
                ctx.setFormat(fmt2)
                if not ctx.create():
                    logger.info("BlurEngine: OpenGL context creation failed — GPU blur unavailable")
                    return

            surface = QOffscreenSurface()
            surface.setFormat(ctx.format())
            surface.create()
            if not surface.isValid():
                logger.info("BlurEngine: offscreen surface creation failed — GPU blur unavailable")
                return

            self._ctx = ctx
            self._surface = surface
            self.is_available = True
            logger.info("BlurEngine: GPU blur available (%s)", ctx.format().renderableType().name)
        except Exception as e:
            logger.info("BlurEngine: GPU init failed (%s) — will use CPU fallback", e)
            self.is_available = False

    def _init_pipeline(self):
        """Lazy-init the shader program and quad VBO (must be called with context current)."""
        if self._initialized_pipeline:
            return True
        try:
            from PySide6.QtOpenGL import QOpenGLShaderProgram, QOpenGLShader
            program = QOpenGLShaderProgram()
            if not program.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Vertex, _BLUR_VERT_SRC):
                logger.warning("BlurEngine: vertex shader compile failed: %s", program.log())
                return False
            if not program.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Fragment, _BLUR_FRAG_SRC):
                logger.warning("BlurEngine: fragment shader compile failed: %s", program.log())
                return False
            program.bindAttributeLocation("a_position", 0)
            program.bindAttributeLocation("a_texcoord", 1)
            if not program.link():
                logger.warning("BlurEngine: shader link failed: %s", program.log())
                return False
            self._program = program
            self._tex_loc = program.uniformLocation("u_texture")
            self._dir_loc = program.uniformLocation("u_direction")
            self._texel_loc = program.uniformLocation("u_texel_size")
            self._initialized_pipeline = True
            return True
        except Exception as e:
            logger.warning("BlurEngine: pipeline init failed: %s", e)
            return False

    def blur(self, source: QPixmap, passes: int, radius: float) -> Optional[QPixmap]:
        """Performs multi-pass Gaussian blur on the GPU. Returns blurred QPixmap or None on failure."""
        if not self.is_available or source.isNull():
            return None

        try:
            if not self._ctx.makeCurrent(self._surface):
                return None

            if not self._init_pipeline():
                self._ctx.doneCurrent()
                return None

            from PySide6.QtOpenGL import QOpenGLFramebufferObject, QOpenGLFramebufferObjectFormat

            # Get Qt OpenGL functions (no PyOpenGL needed)
            gl = self._ctx.functions()
            if gl is None:
                self._ctx.doneCurrent()
                return None

            w, h = source.width(), source.height()

            # Ensure FBOs match size
            if self._fbo_size != (w, h) or self._fbo_a is None or self._fbo_b is None:
                fmt = QOpenGLFramebufferObjectFormat()
                self._fbo_a = QOpenGLFramebufferObject(w, h, fmt)
                self._fbo_b = QOpenGLFramebufferObject(w, h, fmt)
                self._fbo_size = (w, h)

            # Upload source pixmap as a GL texture
            img = source.toImage().convertToFormat(QImage.Format.Format_RGBA8888)
            # Use QOpenGLTexture for clean texture management
            from PySide6.QtOpenGL import QOpenGLTexture
            src_texture = QOpenGLTexture(img)
            src_texture.setMinificationFilter(QOpenGLTexture.Filter.Linear)
            src_texture.setMagnificationFilter(QOpenGLTexture.Filter.Linear)
            src_texture.setWrapMode(QOpenGLTexture.WrapMode.ClampToEdge)
            src_tex_id = src_texture.textureId()

            texel_w = 1.0 / float(w)
            texel_h = 1.0 / float(h)

            passes = max(1, min(passes, 10))

            self._program.bind()
            self._program.setUniformValue(self._tex_loc, 0)

            # Multi-pass blur: each pass = horizontal + vertical
            read_tex = src_tex_id
            for p in range(passes):
                # Horizontal pass → FBO-B
                self._fbo_b.bind()
                gl.glViewport(0, 0, w, h)
                gl.glActiveTexture(0x84C0)  # GL_TEXTURE0
                gl.glBindTexture(0x0DE1, read_tex)  # GL_TEXTURE_2D
                self._program.setUniformValue(self._dir_loc, radius, 0.0)
                self._program.setUniformValue(self._texel_loc, texel_w, texel_h)
                self._draw_quad(gl)
                self._fbo_b.release()

                # Vertical pass → FBO-A
                self._fbo_a.bind()
                gl.glViewport(0, 0, w, h)
                gl.glActiveTexture(0x84C0)  # GL_TEXTURE0
                gl.glBindTexture(0x0DE1, self._fbo_b.texture())  # GL_TEXTURE_2D
                self._program.setUniformValue(self._dir_loc, 0.0, radius)
                self._program.setUniformValue(self._texel_loc, texel_w, texel_h)
                self._draw_quad(gl)
                self._fbo_a.release()

                read_tex = self._fbo_a.texture()

            self._program.release()

            # Read result from FBO-A
            result_image = self._fbo_a.toImage()

            # Cleanup source texture
            src_texture.destroy()

            self._ctx.doneCurrent()

            if result_image.isNull():
                return None

            return QPixmap.fromImage(result_image)

        except Exception as e:
            logger.warning("BlurEngine: GPU blur failed (%s) — will fallback to CPU", e)
            try:
                self._ctx.doneCurrent()
            except Exception:
                pass
            return None

    def _draw_quad(self, gl):
        """Draws a fullscreen quad using QOpenGLShaderProgram vertex attributes."""
        import array
        # Fullscreen quad: position (x,y) + texcoord (u,v)
        quad_data = array.array('f', [
            -1.0, -1.0,  0.0, 1.0,
             1.0, -1.0,  1.0, 1.0,
             1.0,  1.0,  1.0, 0.0,
            -1.0, -1.0,  0.0, 1.0,
             1.0,  1.0,  1.0, 0.0,
            -1.0,  1.0,  0.0, 0.0,
        ])
        # Use QOpenGLShaderProgram's enableAttributeArray + setAttributeArray
        self._program.enableAttributeArray(0)
        self._program.enableAttributeArray(1)

        # Extract position and texcoord arrays
        positions = []
        texcoords = []
        for i in range(6):
            base = i * 4
            positions.extend([quad_data[base], quad_data[base + 1]])
            texcoords.extend([quad_data[base + 2], quad_data[base + 3]])

        self._program.setAttributeArray(0, positions, 2)
        self._program.setAttributeArray(1, texcoords, 2)

        gl.glDrawArrays(0x0004, 0, 6)  # GL_TRIANGLES

        self._program.disableAttributeArray(0)
        self._program.disableAttributeArray(1)

    def cleanup(self):
        """Releases GPU resources."""
        if self._ctx and self.is_available:
            try:
                self._ctx.makeCurrent(self._surface)
                self._program = None
                self._fbo_a = None
                self._fbo_b = None
                self._ctx.doneCurrent()
            except Exception:
                pass
        self._ctx = None
        self._surface = None
        self.is_available = False


# ──────────────────────────────────────────────────────────────────────
# Software (CPU) Backend
# ──────────────────────────────────────────────────────────────────────

class SoftwareBlurBackend:
    """CPU-based blur using iterative downscale/upscale (box blur approximation).

    This is the exact algorithm previously used in Desktop._update_blurred_backdrop()
    and SharedBlurProvider.save_blurred_wallpaper(), extracted here as a backend.
    """

    is_available: bool = True  # Always available

    @staticmethod
    def blur(source: QPixmap, intensity: str, working_max: int = BLUR_WORKING_MAX_DIM) -> Optional[QPixmap]:
        """Performs iterative downscale/upscale blur. Returns blurred QPixmap."""
        if source.isNull():
            return None

        try:
            preset = INTENSITY_PRESETS.get(intensity, INTENSITY_PRESETS["high"])
            steps = preset["cpu_steps"]

            full_w = max(320, source.width())
            full_h = max(320, source.height())

            # Working resolution cap (aspect preserved)
            longest = max(full_w, full_h)
            if longest > working_max:
                ratio = working_max / float(longest)
                w = max(160, int(full_w * ratio))
                h = max(160, int(full_h * ratio))
                current = source.scaled(
                    QSize(w, h),
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
            else:
                w, h = full_w, full_h
                current = source

            # Iterative downscale/upscale passes
            for step_w, step_h in steps:
                current = current.scaled(
                    QSize(max(1, w // step_w), max(1, h // step_h)),
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )

            # Upscale back to working resolution
            current = current.scaled(
                QSize(w if longest <= working_max else full_w,
                      h if longest <= working_max else full_h),
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )

            # If we worked at reduced resolution, upscale to full
            if longest > working_max:
                pass  # Already upscaled to full_w×full_h in the last step
            elif (w, h) != (full_w, full_h):
                current = current.scaled(
                    QSize(full_w, full_h),
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )

            return current

        except Exception as e:
            logger.warning("BlurEngine: CPU blur failed: %s", e)
            return None


# ──────────────────────────────────────────────────────────────────────
# BlurEngine Singleton
# ──────────────────────────────────────────────────────────────────────

class BlurEngine:
    """Central blur engine with auto GPU/CPU backend selection.

    Reads ``theme.blurBackend`` from config to determine preference:
      - ``"auto"`` (default): tries GPU first, falls back to CPU
      - ``"gpu"``: GPU only, falls back to CPU if unavailable
      - ``"cpu"``: CPU only, never attempts GPU

    Usage::

        from src.vitre_shell.core.blur_engine import blur_engine
        result = blur_engine.blur(pixmap, intensity="high")
    """

    _instance: Optional["BlurEngine"] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True

        self._gpu_backend: Optional[GPUBlurBackend] = None
        self._sw_backend = SoftwareBlurBackend()
        self._preference: str = "auto"  # "auto", "gpu", "cpu"
        self._active_backend: str = "cpu"  # what's actually in use
        self._backends_initialized = False
        self._load_preference()

    @property
    def active_backend(self) -> str:
        self._ensure_backends()
        return self._active_backend

    def _ensure_backends(self):
        if self._backends_initialized:
            return
        self._init_backends()
        self._backends_initialized = True

    def _load_preference(self):
        """Reads blur backend preference from config."""
        try:
            from src.vitre_shell.core.config import config
            self._preference = str(config.get("theme.blurBackend", "auto")).lower()
            if self._preference not in ("auto", "gpu", "cpu"):
                self._preference = "auto"
        except Exception:
            self._preference = "auto"

        # Environment variable override (useful for testing)
        env_val = os.environ.get("VITRE_BLUR_BACKEND", "").lower()
        if env_val in ("auto", "gpu", "cpu"):
            self._preference = env_val

    def _init_backends(self):
        """Initializes backends based on preference and hardware environment."""
        if self._preference == "cpu":
            self._active_backend = "cpu"
            logger.info("BlurEngine: using CPU backend (preference=cpu)")
            return

        # Check for VM / software rendering environment (VirtualBox, QEMU, LLVMpipe)
        is_vm_or_software = (
            os.environ.get("LIBGL_ALWAYS_SOFTWARE") == "1" or
            os.environ.get("WLR_RENDERER") == "pixman" or
            os.environ.get("QT_QUICK_BACKEND") == "software" or
            os.path.exists("/dev/vboxguest") or
            os.path.exists("/sys/module/vboxvideo") or
            os.path.exists("/sys/module/vmwgfx")
        )
        if is_vm_or_software and self._preference == "auto":
            self._active_backend = "cpu"
            logger.info("BlurEngine: VM or software rendering detected — defaulting to CPU backend")
            return

        # Try GPU
        self._gpu_backend = GPUBlurBackend()
        if self._gpu_backend.is_available:
            self._active_backend = "gpu"
            logger.info("BlurEngine: using GPU backend")
        else:
            self._gpu_backend = None
            self._active_backend = "cpu"
            if self._preference == "gpu":
                logger.warning("BlurEngine: GPU requested but unavailable — falling back to CPU")
            else:
                logger.info("BlurEngine: GPU unavailable — using CPU backend")

    @property
    def active_backend(self) -> str:
        """Returns the currently active backend: ``"gpu"`` or ``"cpu"``."""
        self._ensure_backends()
        return self._active_backend

    def is_gpu_available(self) -> bool:
        """Returns True if GPU blur is available and active."""
        self._ensure_backends()
        return self._gpu_backend is not None and self._gpu_backend.is_available

    def blur(self, source: QPixmap, intensity: str = "high",
             working_max: int = BLUR_WORKING_MAX_DIM) -> Optional[QPixmap]:
        """Generates a blurred version of the source pixmap.

        Args:
            source: The source wallpaper QPixmap.
            intensity: Blur intensity preset (low/medium/high/very_high/ultra).
            working_max: Maximum working dimension (resolution cap).

        Returns:
            Blurred QPixmap, or None on total failure.
        """
        if source.isNull():
            return None

        self._ensure_backends()

        preset = INTENSITY_PRESETS.get(intensity, INTENSITY_PRESETS["high"])

        t0 = time.perf_counter()

        # Prepare working-resolution source
        full_w = max(320, source.width())
        full_h = max(320, source.height())
        longest = max(full_w, full_h)

        if longest > working_max:
            ratio = working_max / float(longest)
            work_w = max(160, int(full_w * ratio))
            work_h = max(160, int(full_h * ratio))
            work_source = source.scaled(
                QSize(work_w, work_h),
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
        else:
            work_w, work_h = full_w, full_h
            work_source = source

        result = None

        # Try GPU backend first
        if self._active_backend == "gpu" and self._gpu_backend:
            result = self._gpu_backend.blur(
                work_source,
                passes=preset["gpu_passes"],
                radius=preset["gpu_radius"]
            )
            if result is None:
                # GPU failed at runtime — fallback to CPU for this call
                logger.warning("BlurEngine: GPU blur failed at runtime, falling back to CPU")

        # CPU backend (fallback or primary)
        if result is None:
            result = self._sw_backend.blur(work_source, intensity, working_max=working_max)

        # Upscale to full resolution if we worked at reduced size
        if result is not None and not result.isNull() and longest > working_max:
            result = result.scaled(
                QSize(full_w, full_h),
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )

        elapsed = (time.perf_counter() - t0) * 1000
        backend_used = "gpu" if (self._active_backend == "gpu" and self._gpu_backend
                                  and result is not None) else "cpu"
        logger.debug("BlurEngine: blur(%s, %dx%d) → %.1fms [%s]",
                      intensity, full_w, full_h, elapsed, backend_used)

        return result


# Module-level singleton instance
blur_engine = BlurEngine()

__all__ = [
    "BlurEngine",
    "GPUBlurBackend",
    "SoftwareBlurBackend",
    "blur_engine",
    "INTENSITY_PRESETS",
    "BLUR_WORKING_MAX_DIM",
]
