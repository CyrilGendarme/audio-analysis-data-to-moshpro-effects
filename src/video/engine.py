"""Video output: renders the video layer from the control bus and streams it.

Runs in its own thread (the OpenGL context and the blocking ffmpeg pipe live
there), at a fixed frame rate. Each frame samples the bus at its own render
time, so glides and beat pulses are frame-accurate. Late frames are dropped,
never queued.
"""

import logging
import threading
import time
from typing import Optional

from ..outputs.bus import ControlBus
from ..outputs.targets import VIDEO_CONTROLS
from .stream import DEFAULT_OUTPUT, FFmpegStream

logger = logging.getLogger(__name__)

CONTROL_NAMES = [f"video.{name}" for name in VIDEO_CONTROLS] + ["key.hue"]
DEFAULT_SIZE = {"gpu": (1920, 1080, 60.0), "cpu": (1280, 720, 30.0)}


def create_renderer(backend: str, width: Optional[int], height: Optional[int], source: str):
    """Renderer for ``backend`` ("auto", "gpu" or "cpu"). Auto uses the GPU when a
    hardware OpenGL 3.3 context is available, otherwise the CPU."""
    backend = (backend or "auto").lower()
    errors = []
    if backend in ("auto", "gpu"):
        try:
            from .gpu import GPURenderer, create_context, is_software

            ctx = create_context()
            if backend == "auto" and is_software(ctx):
                errors.append(f"software OpenGL only ({ctx.info.get('GL_RENDERER')})")
                ctx.release()
            else:
                w, h, _ = DEFAULT_SIZE["gpu"]
                return GPURenderer(width or w, height or h, source, ctx=ctx)
        except Exception as e:  # noqa: BLE001
            if backend == "gpu":
                raise
            errors.append(str(e))
    if errors:
        logger.info(f"Video: GPU not used ({'; '.join(errors)}), rendering on the CPU")
    from .cpu import CPURenderer

    w, h, _ = DEFAULT_SIZE["cpu"]
    return CPURenderer(width or w, height or h, source)


class VideoOutput:
    def __init__(
        self,
        bus: ControlBus,
        source: str = "plasma",
        output: str = DEFAULT_OUTPUT,
        backend: str = "auto",
        width: Optional[int] = None,
        height: Optional[int] = None,
        fps: Optional[float] = None,
        encoder: str = "auto",
        bitrate: Optional[str] = None,
    ):
        self.bus = bus
        self.source = source
        self.output = output
        self.backend = backend
        self.width, self.height, self.fps = width, height, fps
        self.encoder = encoder
        self.bitrate = bitrate
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self._ready = threading.Event()
        self.error: Optional[BaseException] = None
        self.renderer_name = None
        self.stream: Optional[FFmpegStream] = None
        self.frames_rendered = 0
        self.frames_dropped = 0
        self.render_ms = 0.0  # Moving average

    def start(self, timeout: float = 30.0):
        """Start the render thread; raises if the renderer or ffmpeg can't start."""
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="video", daemon=True)
        self._thread.start()
        self._ready.wait(timeout)
        if self.error is not None:
            raise RuntimeError(f"Video output failed to start: {self.error}") from self.error

    def _run(self):
        renderer = stream = None
        try:
            renderer = create_renderer(self.backend, self.width, self.height, self.source)
            self.renderer_name = renderer.name
            fps = self.fps or DEFAULT_SIZE[renderer.name][2]
            stream = self.stream = FFmpegStream(
                renderer.width, renderer.height, fps, self.output, self.encoder, self.bitrate
            )
            logger.info(
                f"Video: {renderer.width}x{renderer.height} @ {fps:g} fps on {renderer.name.upper()} "
                f"({renderer.info}), source '{self.source}', encoder {stream.encoder} -> {self.output}"
            )
        except BaseException as e:  # noqa: BLE001
            self.error = e
            self._ready.set()
            if renderer is not None:
                renderer.close()
            return
        self._ready.set()

        period = 1.0 / fps
        started = time.perf_counter()
        next_at = started
        try:
            while not self._stop.is_set():
                now = time.perf_counter()
                if now < next_at:
                    time.sleep(min(next_at - now, 0.05))
                    continue
                if now - next_at > period:  # Late by more than a frame: drop, don't catch up
                    skipped = int((now - next_at) / period)
                    self.frames_dropped += skipped
                    next_at += skipped * period
                t = now - started
                controls = self.bus.snapshot(CONTROL_NAMES, now)
                frame = renderer.render(controls, t)
                self.render_ms = self.render_ms * 0.95 + (time.perf_counter() - now) * 1000 * 0.05
                self.frames_rendered += 1
                if not stream.write(frame):
                    self.frames_dropped += 1
                next_at += period
        except BaseException as e:  # noqa: BLE001
            self.error = e
            logger.exception("Video output stopped")
        finally:
            stream.close()
            renderer.close()

    def stop(self, timeout: float = 5.0):
        self._stop.set()
        if self.stream is not None and self._thread is not None and self._thread.is_alive():
            # Unblock a write stuck on an SRT listener nobody connected to
            self.stream.close()
        if self._thread is not None:
            self._thread.join(timeout)
            self._thread = None

    def stats(self) -> str:
        return (
            f"video {self.frames_rendered} frames ({self.frames_dropped} dropped), "
            f"render {self.render_ms:.1f} ms"
        )
