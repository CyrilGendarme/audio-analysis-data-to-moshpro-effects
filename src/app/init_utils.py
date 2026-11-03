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

        return ctypes.windll.winmm.timeBeginPeriod(1) == 0
    except Exception as e:  # pragma: no cover - platform specific
        logger.debug(f"High resolution timer unavailable: {e}")
        return False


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

    try:
        logger.info("Running loopMIDI setup...")
        result = subprocess.run(
            [str(batch_file)], shell=True, capture_output=True, text=True, timeout=15
        )
        if result.returncode == 0:
            logger.info("loopMIDI setup completed successfully")
            if result.stdout:
                logger.debug(f"Setup output: {result.stdout}")
        else:
            logger.warning(f"loopMIDI setup returned code {result.returncode}")
            if result.stderr:
                logger.warning(f"Setup errors: {result.stderr}")
    except subprocess.TimeoutExpired:
        logger.warning("loopMIDI setup timed out")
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
        "midi_smoothing_steps": int(os.getenv("MIDI_SMOOTHING_STEPS", "100")),
        "midi_smoothing_delay": float(os.getenv("MIDI_SMOOTHING_DELAY", "0.01")),
        "midi_smoothing_value_per_step": int(os.getenv("MIDI_SMOOTHING_VALUE_PER_STEP", "3")),
        "log_level": os.getenv("LOGLEVEL", "INFO"),
    }
