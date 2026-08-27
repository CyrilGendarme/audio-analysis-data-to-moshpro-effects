"""
Application initialization and setup utilities.

Utilities for initializing MIDI, effects, and tonality configurations.
"""

import logging
import subprocess
import sys
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


def ensure_loop_midi_setup():
    """
    Ensure loopMIDI is running and virtual MIDI port is configured.

    This runs the ensure_loop_midi_setup.bat batch file to:
    - Start loopMIDI if not already running
    - Create the "Audio Analysis To Moshpro" virtual MIDI port
    """
    if sys.platform != "win32":
        logger.warning(
            "loopMIDI setup is Windows-only, skipping on non-Windows platform"
        )
        return

    batch_file = Path(__file__).parent.parent / "ensure_loop_midi_setup.bat"

    if not batch_file.exists():
        logger.warning(f"loopMIDI setup batch file not found: {batch_file}")
        return

    try:
        logger.info("Running loopMIDI setup...")
        result = subprocess.run(
            [str(batch_file)], shell=True, capture_output=True, text=True, timeout=10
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
    """
    Validate that configuration files exist.
    
    Args:
        effects_config: Visual effects configuration name
        tonality_config: Tonality configuration name
        
    Returns:
        True if both configs exist, False otherwise
    """
    # This is a placeholder - actual validation would check for config files
    return bool(effects_config and tonality_config)


def get_app_config() -> dict:
    """
    Get default application configuration.
    
    Returns:
        Dictionary with default app configuration
    """
    return {
        "effects_config": "configA",
        "tonality_config": "config_1",
        "api_host": "127.0.0.1",
        "api_port": 8768,
        "midi_output": None,
        "log_level": "INFO",
    }
