#!/usr/bin/env python3
"""
Launcher script for the MIDI Helper GUI.

Usage:
    python gui_helper.py
"""

import sys
import subprocess
from pathlib import Path

# Add src to path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path.parent))

from src.gui_midi_helper import launch_gui


def ensure_loop_midi_setup():
    """
    Ensure loopMIDI is running and virtual MIDI port is configured.
    """
    import platform
    
    if platform.system() != "Windows":
        print("loopMIDI setup is Windows-only, skipping on non-Windows platform")
        return
    
    batch_file = Path(__file__).parent / "ensure_loop_midi_setup.bat"
    
    if not batch_file.exists():
        print(f"Warning: loopMIDI setup batch file not found: {batch_file}")
        return
    
    try:
        print("Ensuring loopMIDI is running and configured...")
        result = subprocess.run(
            [str(batch_file)],
            shell=True,
            capture_output=True,
            text=True,
            timeout=10
        )
        
        if result.returncode == 0:
            print("✓ loopMIDI setup completed")
        else:
            print(f"⚠ loopMIDI setup returned code {result.returncode}")
            if result.stderr:
                print(f"  Errors: {result.stderr}")
    except subprocess.TimeoutExpired:
        print("⚠ loopMIDI setup timed out")
    except Exception as e:
        print(f"✗ Failed to run loopMIDI setup: {e}")


if __name__ == "__main__":
    ensure_loop_midi_setup()
    launch_gui()
