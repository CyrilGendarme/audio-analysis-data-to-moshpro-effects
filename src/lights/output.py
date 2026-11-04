"""Sends rendered LED frames to a Raspberry Pi agent (or any WLED/DDP device) over UDP."""

import asyncio
import logging
import socket
import time
from typing import Optional

from ..outputs.bus import ControlBus
from . import ddp
from .renderer import CONTROL_NAMES, LightRenderer

logger = logging.getLogger(__name__)


class LightsOutput:
    """Renders the light controls at ``fps`` and streams them with DDP.

    Unchanged frames are not re-sent, except a keep-alive every ``keepalive_s`` so
    the agent knows the app is still running (it blacks out the strip otherwise).
    UDP needs no connection: the Pi can start before or after the app.
    """

    def __init__(
        self,
        bus: ControlBus,
        host: str,
        pixel_count: int,
        port: int = ddp.PORT,
        fps: float = 60.0,
        mirror: bool = True,
        follow_key: bool = True,
        keepalive_s: float = 1.0,
    ):
        self.bus = bus
        self.address = (host, port)
        self.fps = max(1.0, fps)
        self.keepalive_s = keepalive_s
        self.renderer = LightRenderer(pixel_count, mirror=mirror, follow_key=follow_key)
        self._sock: Optional[socket.socket] = None
        self._task: Optional[asyncio.Task] = None
        self._sequence = 0
        self.frames_sent = 0
        self.send_errors = 0

    async def start(self):
        if self._task is not None:
            return
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.setblocking(False)
        self._task = asyncio.create_task(self._run(), name="lights")
        logger.info(
            f"Lights: {self.renderer.pixel_count} pixels -> DDP udp://{self.address[0]}:{self.address[1]} "
            f"at {self.fps:g} fps"
        )

    def send_frame(self, rgb: bytes):
        for packet in ddp.encode_frame(rgb, self._sequence):
            try:
                self._sock.sendto(packet, self.address)
            except (BlockingIOError, OSError) as e:
                self.send_errors += 1
                if self.send_errors in (1, 100) or self.send_errors % 1000 == 0:
                    logger.warning(f"Lights: send to {self.address[0]}:{self.address[1]} failed ({e})")
                return
        self._sequence += 1
        self.frames_sent += 1

    async def _run(self):
        period = 1.0 / self.fps
        last_frame = None
        last_sent_at = 0.0
        next_at = time.perf_counter()
        try:
            while True:
                now = time.perf_counter()
                controls = self.bus.snapshot(CONTROL_NAMES, now)
                frame = self.renderer.render(controls, now).tobytes()
                if frame != last_frame or now - last_sent_at >= self.keepalive_s:
                    self.send_frame(frame)
                    last_frame, last_sent_at = frame, now
                next_at += period
                delay = next_at - time.perf_counter()
                if delay < -period:  # Fell behind (e.g. machine busy): don't try to catch up
                    next_at = time.perf_counter()
                    delay = 0
                await asyncio.sleep(max(0.0, delay))
        except asyncio.CancelledError:
            pass

    async def stop(self, blackout: bool = True):
        task, self._task = self._task, None
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        if self._sock is not None:
            if blackout:
                self.send_frame(bytes(self.renderer.pixel_count * 3))
            self._sock.close()
            self._sock = None
