"""
Application initialization and setup utilities.
"""

import logging
import os
import subprocess
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def load_env():
    """Load a ``.env`` file from the project root, if python-dotenv is installed.

    Variables already set in the environment take precedence.
    """
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv(PROJECT_ROOT / ".env", override=False)


def configure_logging(level: str | None = None):
    """Configure root logging from ``level`` or the LOGLEVEL env var (default INFO)."""
    name = (level or os.getenv("LOGLEVEL", "INFO")).upper()
    logging.basicConfig(
        level=getattr(logging, name, logging.INFO),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )


def enable_high_resolution_timer() -> bool:
    """Ask Windows for a 1 ms system timer for the lifetime of the process.

    asyncio sleeps on Windows otherwise round up to the ~15.6 ms default tick,
    which coarsens CC glides (10 ms steps) and envelope rendering (4 ms ticks).
    The request is released automatically when the process exits.
    """
    if sys.platform != "win32":
        return False
    try:
        import ctypes

        try:
            _disable_power_throttling()
        except Exception as e:  # Older Windows: no ProcessPowerThrottling
            logger.debug(f"Power throttling opt-out unavailable: {e}")
        return ctypes.windll.winmm.timeBeginPeriod(1) == 0
    except Exception as e:  # pragma: no cover - platform specific
        logger.debug(f"High resolution timer unavailable: {e}")
        return False


def _disable_power_throttling():
    """Opt out of Windows 11 power throttling for this process.

    Windows 11 ignores a process's timer-resolution request once it owns a window that
    isn't visible (a minimized video window, SDL's hidden helper window): asyncio sleeps
    then round up to ~15.6 ms again. It may also run the process at reduced speed
    (EcoQoS) when it's in the background. Both are wrong for live visuals.
    """
    import ctypes
    from ctypes import wintypes

    class PROCESS_POWER_THROTTLING_STATE(ctypes.Structure):
        _fields_ = [("Version", wintypes.ULONG), ("ControlMask", wintypes.ULONG), ("StateMask", wintypes.ULONG)]

    EXECUTION_SPEED, IGNORE_TIMER_RESOLUTION = 0x1, 0x4
    state = PROCESS_POWER_THROTTLING_STATE(1, EXECUTION_SPEED | IGNORE_TIMER_RESOLUTION, 0)  # 0 = never throttle
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.SetProcessInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    kernel32.SetProcessInformation.restype = wintypes.BOOL
    if not kernel32.SetProcessInformation(kernel32.GetCurrentProcess(), 4,  # ProcessPowerThrottling
                                          ctypes.byref(state), ctypes.sizeof(state)):
        raise OSError(ctypes.get_last_error(), "SetProcessInformation failed")


def ensure_loop_midi_setup():
    """
    Ensure loopMIDI is running and the virtual MIDI port is configured.

    Runs ensure_loop_midi_setup.bat (project root), which:
    - Starts loopMIDI if not already running
    - Creates the "Audio Analysis To Moshpro" virtual MIDI port
    """
    if sys.platform != "win32":
        logger.info("loopMIDI setup is Windows-only, skipping")
        return

    batch_file = PROJECT_ROOT / "ensure_loop_midi_setup.bat"
    if not batch_file.exists():
        logger.warning(f"loopMIDI setup batch file not found: {batch_file}")
        return

    # Output goes to a temp file, not a pipe: when the script starts loopMIDI, the
    # loopMIDI process inherits the script's stdout and keeps it open for its whole
    # life, so reading a pipe would wait forever (even past a timeout).
    import tempfile

    try:
        logger.info("Running loopMIDI setup...")
        with tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace") as out:
            proc = subprocess.Popen(
                ["cmd", "/c", str(batch_file)],
                stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
            )
            try:
                returncode = proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
                logger.warning("loopMIDI setup timed out, continuing")
                return
            out.seek(0)
            output = out.read().strip()
        if returncode == 0:
            logger.info("loopMIDI setup completed")
            for line in output.splitlines():
                logger.debug(f"  {line}")
        else:
            logger.warning(f"loopMIDI setup returned code {returncode}: {output}")
    except Exception as e:
        logger.error(f"Failed to run loopMIDI setup: {e}")


def validate_config_names(effects_config: str, tonality_config: str) -> bool:
    """Check that the named effects and tonality configs exist on disk."""
    from ..config.loader import DEFAULT_EFFECTS_PATH, DEFAULT_TONALITY_PATH

    return (DEFAULT_EFFECTS_PATH / effects_config).is_dir() and (
        DEFAULT_TONALITY_PATH / f"{tonality_config}.py"
    ).is_file()


def get_app_config() -> dict:
    """Application configuration from the environment (with defaults)."""
    return {
        "effects_config": os.getenv("EFFECTS_CONFIG", "configA"),
        "tonality_config": os.getenv("TONALITY_CONFIG", "config_1"),
        "api_host": os.getenv("MOSHPRO_API_HOST", "127.0.0.1"),
        "api_port": int(os.getenv("MOSHPRO_API_PORT", "8768")),
        "midi_output": os.getenv("MIDI_OUTPUT", "Audio Analysis To Moshpro") or None,
        "midi_glide_ms": float(os.getenv("MIDI_GLIDE_MS", "80")),
        "midi_glide_ms_per_unit": float(os.getenv("MIDI_GLIDE_MS_PER_UNIT", "2")),
        "midi_glide_adaptive": os.getenv("MIDI_GLIDE_ADAPTIVE", "1").strip().lower() not in ("0", "false", "no", "off"),
        "log_level": os.getenv("LOGLEVEL", "INFO"),
        "midi_enabled": _flag("MIDI_ENABLED", True),
        "video": _video_options(),
        "lights": _lights_options(),
    }


def _flag(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    return value.strip().lower() not in ("0", "false", "no", "off")


def _video_options():
    """VideoOutput settings, or None when VIDEO_ENABLED is off."""
    if not _flag("VIDEO_ENABLED", False):
        return None
    from ..video.stream import DEFAULT_OUTPUT

    options = {
        "source": os.getenv("VIDEO_SOURCE", "plasma"),
        "output": os.getenv("VIDEO_OUTPUT", DEFAULT_OUTPUT),
        "backend": os.getenv("VIDEO_RENDERER", "auto"),
        "encoder": os.getenv("VIDEO_ENCODER", "auto"),
        "bitrate": os.getenv("VIDEO_BITRATE") or None,
        # Screen output: "window" (preview) or a monitor number (1 = primary, 2 = HDMI/USB-C...)
        "display": os.getenv("VIDEO_DISPLAY") or None,
    }
    if os.getenv("VIDEO_DISPLAY_FULLSCREEN", "").strip():
        options["display_fullscreen"] = _flag("VIDEO_DISPLAY_FULLSCREEN", True)
    size = os.getenv("VIDEO_SIZE", "").lower().strip()
    if size:
        width, height = size.split("x")
        options["width"], options["height"] = int(width), int(height)
    if os.getenv("VIDEO_FPS"):
        options["fps"] = float(os.getenv("VIDEO_FPS"))
    return options


def _lights_options():
    """LightsOutput settings, or None when LIGHTS_HOST is empty."""
    host = os.getenv("LIGHTS_HOST", "").strip()
    if not host:
        return None
    return {
        "host": host,
        "port": int(os.getenv("LIGHTS_PORT", "4048")),
        "pixel_count": int(os.getenv("LIGHTS_COUNT", "60")),
        "fps": float(os.getenv("LIGHTS_FPS", "60")),
        "mirror": _flag("LIGHTS_MIRROR", True),
        "follow_key": _flag("LIGHTS_FOLLOW_KEY", True),
    }
