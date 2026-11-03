"""
Launcher script for the MIDI Helper GUI.

Usage:
    python gui_helper.py
"""

from src.app import configure_logging, ensure_loop_midi_setup
from src.gui.midi_helper import launch_gui

if __name__ == "__main__":
    configure_logging()
    ensure_loop_midi_setup()
    launch_gui()
