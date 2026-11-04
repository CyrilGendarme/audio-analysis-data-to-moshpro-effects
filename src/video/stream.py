"""Encodes rendered frames with ffmpeg and streams them (SRT, UDP, RTMP or a file).

The stream is H.264 in MPEG-TS (FLV for RTMP), which both OBS (Media Source) and
ffmpeg/ffplay read directly, on Windows and Linux, locally or across a LAN/VPN.

The encoder is the first one that actually works on this machine: NVIDIA NVENC,
AMD AMF, Intel QSV, Apple VideoToolbox, then x264 (CPU). Each gets low-latency
settings: no B-frames, one keyframe per second, zero-latency tuning.
"""

import logging
import re
import shutil
import subprocess
import threading
import time
from functools import lru_cache
from typing import Dict, List, Optional

from ..app.child_process import bind_to_this_process, child_popen_kwargs

logger = logging.getLogger(__name__)

ENCODER_PREFERENCE = ("h264_nvenc", "h264_amf", "h264_qsv", "h264_videotoolbox", "libx264")

ENCODER_OPTIONS = {
    "h264_nvenc": ["-preset", "p1", "-tune", "ull", "-zerolatency", "1", "-rc", "cbr"],
    "h264_amf": ["-usage", "ultralowlatency", "-quality", "speed", "-rc", "cbr", "-max_b_frames", "0"],
    "h264_qsv": ["-preset", "veryfast", "-look_ahead", "0", "-async_depth", "1"],
    "h264_videotoolbox": ["-realtime", "1", "-allow_sw", "1"],
    "libx264": ["-preset", "ultrafast", "-tune", "zerolatency"],
}

DEFAULT_OUTPUT = "srt://0.0.0.0:9000?mode=listener&latency=50000&pkt_size=1316"


def ffmpeg_path() -> str:
    path = shutil.which("ffmpeg")
    if path:
        return path
    try:
        import imageio_ffmpeg  # Bundled binary, if installed

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as e:  # noqa: BLE001
        raise FileNotFoundError("ffmpeg not found: install it or `pip install imageio-ffmpeg`") from e


@lru_cache(maxsize=None)
def encoder_works(ffmpeg: str, encoder: str) -> bool:
    """Whether ``encoder`` really encodes here (being listed isn't enough: NVENC
    is listed on machines without an NVIDIA GPU)."""
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=30",
           "-frames:v", "5", "-c:v", encoder, "-pix_fmt", "yuv420p", "-f", "null", "-"]
    try:
        return subprocess.run(cmd, capture_output=True, timeout=15).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def pick_encoder(ffmpeg: str, requested: str = "auto") -> str:
    if requested and requested != "auto":
        return requested
    for encoder in ENCODER_PREFERENCE:
        if encoder_works(ffmpeg, encoder):
            return encoder
    raise RuntimeError("No working H.264 encoder found in ffmpeg")


def container_for(url: str) -> List[str]:
    if url.startswith(("rtmp://", "rtmps://")):
        return ["-f", "flv"]
    if url.lower().endswith((".mp4", ".mkv", ".mov")):
        return []  # Let ffmpeg pick from the extension
    return ["-f", "mpegts", "-mpegts_flags", "+resend_headers"]


def build_command(
    ffmpeg: str, width: int, height: int, fps: float, url: str, encoder: str, bitrate: Optional[str] = None
) -> List[str]:
    bitrate = bitrate or f"{max(1, round(width * height * fps * 0.07 / 1e6))}M"
    gop = str(max(1, round(fps)))
    return [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-framerate", f"{fps:g}",
        "-i", "pipe:0",
        "-c:v", encoder, *ENCODER_OPTIONS.get(encoder, []),
        "-b:v", bitrate, "-maxrate", bitrate, "-bufsize", bitrate,
        "-g", gop, "-bf", "0", "-pix_fmt", "yuv420p",
        "-flush_packets", "1", "-muxdelay", "0", "-muxpreload", "0",
        *container_for(url), url,
    ]


class FFmpegStream:
    """Feeds raw RGB frames to an ffmpeg process; restarts it when it exits
    (e.g. an SRT viewer disconnected and ffmpeg waits for the next one)."""

    def __init__(self, width: int, height: int, fps: float, url: str = DEFAULT_OUTPUT,
                 encoder: str = "auto", bitrate: Optional[str] = None):
        self.width, self.height, self.fps, self.url = width, height, fps, url
        self.ffmpeg = ffmpeg_path()
        self.encoder = pick_encoder(self.ffmpeg, encoder)
        self.command = build_command(self.ffmpeg, width, height, fps, url, self.encoder, bitrate)
        self._proc: Optional[subprocess.Popen] = None
        self._lock = threading.Lock()
        self._next_start = 0.0
        self._closed = False
        self._writing = False
        self._started_at = 0.0
        self._retry_s = 1.0
        self._logged: Dict[str, float] = {}  # message -> last time logged (dedupe across restarts)
        self.restarts = 0
        self.frames_written = 0

    def _start(self):
        self._proc = subprocess.Popen(
            self.command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
            bufsize=0, **child_popen_kwargs(),
        )
        bind_to_this_process(self._proc)  # A crashed/killed app must not leave ffmpeg holding the port
        self._started_at = time.monotonic()
        threading.Thread(target=self._log_stderr, args=(self._proc,), daemon=True).start()

    def _log_once(self, level, message: str, every_s: float = 30.0):
        """Log ``message`` at most once per ``every_s`` (ffmpeg repeats itself on each restart)."""
        key = re.sub(r"@ [0-9a-fA-Fx]+", "", message)
        now = time.monotonic()
        if now - self._logged.get(key, -1e9) >= every_s:
            self._logged[key] = now
            logger.log(level, message)

    def _log_stderr(self, proc):
        disconnected = False
        for line in iter(proc.stderr.readline, b""):
            text = line.decode(errors="replace").strip()
            if not text:
                continue
            if "-10048" in text or "Address already in use" in text or "address already in use" in text:
                self._log_once(logging.ERROR, f"Video: cannot open {self.url}: the port is already used by another "
                               f"program (or a leftover ffmpeg). Pick another port or close that program.")
                continue
            if any(s in text for s in ("Error opening output", "Error opening output file")):
                continue  # Summarised by the line above or the next one
            if any(s in text for s in ("I/O error", "Connection", "Broken pipe", "Error muxing", "Error writing trailer", "Error closing")):
                # A viewer left (SRT) or the destination went away: ffmpeg is restarted.
                # (Right after start it's a failure to open, reported separately.)
                if not disconnected and time.monotonic() - self._started_at >= 2.0:
                    self._log_once(logging.INFO, "Video: viewer disconnected, waiting for the next one", 5.0)
                disconnected = True
                continue
            self._log_once(logging.WARNING, f"ffmpeg: {text}")

    def write(self, frame: bytes) -> bool:
        """Write one frame; False if it was dropped (ffmpeg (re)starting, or closed)."""
        with self._lock:
            if self._closed:
                return False  # Never restart after close() (it would overwrite a file output)
            if self._proc is None or self._proc.poll() is not None:
                now = time.monotonic()
                if self._proc is not None:
                    self.restarts += 1
                    # Failing right away (port busy, bad URL): back off up to 5 s; else retry after 1 s
                    self._retry_s = min(self._retry_s * 2, 5.0) if now - self._started_at < 2.0 else 1.0
                    self._next_start = now + self._retry_s
                    self._log_once(logging.DEBUG, f"ffmpeg exited ({self._proc.returncode}), restarting", 0)
                    self._proc = None
                if now < self._next_start:
                    return False
                self._start()
            proc = self._proc
        self._writing = True
        try:
            proc.stdin.write(frame)  # Blocks while an SRT listener waits for its viewer
            self.frames_written += 1
            return True
        except (BrokenPipeError, OSError, ValueError):
            return False
        finally:
            self._writing = False

    def close(self):
        with self._lock:
            self._closed = True
            proc, self._proc = self._proc, None
        if proc is None:
            return
        if self._writing:
            # Another thread is stuck writing (SRT listener with no viewer). Closing the pipe
            # would wait for that write on Windows, so end ffmpeg first: the write then fails.
            proc.kill()
        try:
            proc.stdin.close()
        except OSError:
            pass
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
