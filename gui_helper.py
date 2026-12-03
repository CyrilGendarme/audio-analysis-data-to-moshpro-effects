"""
Launcher script for the MIDI Helper GUI.

Usage:
    python gui_helper.py
"""

import sys
from pathlib import Path

# Shared UI kit lives in the libs/tkinter-ui-kit git submodule. Make it importable
# even when it was not pip-installed (pip install -e libs/tkinter-ui-kit).
_UI_KIT_DIR = Path(__file__).resolve().parent / "libs" / "tkinter-ui-kit"
if _UI_KIT_DIR.is_dir() and str(_UI_KIT_DIR) not in sys.path:
    sys.path.insert(0, str(_UI_KIT_DIR))

from src.app import configure_logging, ensure_loop_midi_setup
from src.gui.midi_helper import launch_gui

if __name__ == "__main__":
    configure_logging()
    ensure_loop_midi_setup()
    launch_gui()
