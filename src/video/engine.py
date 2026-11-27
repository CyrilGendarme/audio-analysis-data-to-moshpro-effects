"""Video output: renders the video layer from the control bus and sends it to its sinks.

The render thread owns the renderer (and its OpenGL context) and runs at a fixed
frame rate. Each frame samples the bus at its own render time, so glides and beat
pulses are frame-accurate, and is handed to every sink:

- the network/file stream (ffmpeg), and/or
- a screen: preview window or fullscreen on a monitor (HDMI, USB-C, projector...).

Each sink has its own thread and keeps only the newest frame, so a stalled sink
(an SRT stream waiting for its viewer) never delays rendering or the other sink.
Late frames are dropped, never queued.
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


class _StreamSink:
    """Feeds the newest frame to ffmpeg from its own thread (writes may block)."""

    def __init__(self, stream: FFmpegStream):
        self.stream = stream
        self._frame = None
        self._cond = threading.Condition()
        self._stop = False
        self.frames_skipped = 0
        self._thread = threading.Thread(target=self._run, name="video-stream", daemon=True)
        self._thread.start()

    def put(self, frame: bytes):
        with self._cond:
            if self._frame is not None:
                self.frames_skipped += 1
            self._frame = frame
            self._cond.notify()

    def _run(self):
        while True:
            with self._cond:
                self._cond.wait_for(lambda: self._frame is not None or self._stop)
                if self._stop:
                    return
                frame, self._frame = self._frame, None
            self.stream.write(frame)

    def stop(self):
        with self._cond:
            self._stop = True
            self._cond.notify()
        self.stream.close()  # Unblocks a write waiting for an SRT viewer
        self._thread.join(5)


class VideoOutput:
    def __init__(
        self,
        bus: ControlBus,
        source: str = "plasma",
        output: Optional[str] = DEFAULT_OUTPUT,
        backend: str = "auto",
        width: Optional[int] = None,
        height: Optional[int] = None,
        fps: Optional[float] = None,
        encoder: str = "auto",
        bitrate: Optional[str] = None,
        display: Optional[str] = None,
        display_fullscreen: Optional[bool] = None,
    ):
        """
        Args:
            output: ffmpeg destination (SRT/UDP/RTMP URL or file), or None/"none" for no stream.
            display: None = no screen output, "window" = preview window,
                "1", "2"... = fullscreen on that monitor (1 = primary).
            display_fullscreen: override fullscreen (default: on for a monitor, off for the window).
        """
        self.bus = bus
        self.source = source
        self.output = None if (output or "").strip().lower() in ("", "none", "off") else output
        self.display = (display or "").strip().lower() or None
        if self.display in ("none", "off", "0"):
            self.display = None
        self.display_fullscreen = display_fullscreen
        if self.output is None and self.display is None:
            raise ValueError("Video needs an output: a stream (VIDEO_OUTPUT) and/or a screen (VIDEO_DISPLAY)")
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
        self.screen = None
        self.frames_rendered = 0
        self.frames_dropped = 0
        self.render_ms = 0.0  # Moving average

    def start(self, timeout: float = 30.0):
        """Start the render thread; raises if the renderer, ffmpeg or the window can't start."""
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="video", daemon=True)
        self._thread.start()
        self._ready.wait(timeout)
        if self.error is not None:
            raise RuntimeError(f"Video output failed to start: {self.error}") from self.error

    def _open_sinks(self, renderer, fps):
        sinks = []
        if self.output is not None:
            self.stream = FFmpegStream(renderer.width, renderer.height, fps, self.output, self.encoder, self.bitrate)
            sinks.append(_StreamSink(self.stream))
        if self.display is not None:
            from .display import DisplayOutput

            index = None if self.display == "window" else int(self.display) - 1
            self.screen = DisplayOutput(index, self.display_fullscreen)
            self.screen.start(renderer.width, renderer.height)
            sinks.append(self.screen)
        return sinks

    def _run(self):
        renderer = None
        sinks = []
        try:
            renderer = create_renderer(self.backend, self.width, self.height, self.source)
            self.renderer_name = renderer.name
            fps = self.fps or DEFAULT_SIZE[renderer.name][2]
            sinks = self._open_sinks(renderer, fps)
            targets = []
            if self.stream is not None:
                targets.append(f"encoder {self.stream.encoder} -> {self.output}")
            if self.screen is not None:
                targets.append("screen " + ("preview window" if self.display == "window" else f"display {self.display}"))
            logger.info(
                f"Video: {renderer.width}x{renderer.height} @ {fps:g} fps on {renderer.name.upper()} "
                f"({renderer.info}), source '{self.source}', " + ", ".join(targets)
            )
        except BaseException as e:  # noqa: BLE001
            self.error = e
            self._ready.set()
            for sink in sinks:
                sink.stop()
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
                controls = self.bus.snapshot(CONTROL_NAMES, now)
                frame = renderer.render(controls, now - started)
                self.render_ms = self.render_ms * 0.95 + (time.perf_counter() - now) * 1000 * 0.05
                self.frames_rendered += 1
                for sink in sinks:
                    sink.put(frame)
                next_at += period
        except BaseException as e:  # noqa: BLE001
            self.error = e
            logger.exception("Video output stopped")
        finally:
            for sink in sinks:
                sink.stop()
            renderer.close()

    def stop(self, timeout: float = 5.0):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout)
            self._thread = None

    def stats(self) -> str:
        text = f"video {self.frames_rendered} frames ({self.frames_dropped} late), render {self.render_ms:.1f} ms"
        if self.screen is not None:
            text += f", screen {self.screen.frames_shown} shown"
        return text
