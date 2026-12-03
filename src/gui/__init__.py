"""GUI components for effects configuration and MIDI control."""

import sys
from pathlib import Path

# Shared UI kit lives in the libs/tkinter-ui-kit git submodule. Make it importable
# even when it was not pip-installed (pip install -e libs/tkinter-ui-kit), so the
# GUI also works through main.py, `python -m src.gui...` and the tests.
_UI_KIT_DIR = Path(__file__).resolve().parents[2] / "libs" / "tkinter-ui-kit"
if _UI_KIT_DIR.is_dir() and str(_UI_KIT_DIR) not in sys.path:
    sys.path.insert(0, str(_UI_KIT_DIR))

from .effects_config import EffectsConfigGUI, launch_effects_config_gui
from .midi_helper import MIDIHelperGUI, launch_gui
from .error_dialogs import ConnectionErrorDialog

__all__ = [
    "EffectsConfigGUI",
    "launch_effects_config_gui",
    "MIDIHelperGUI",
    "launch_gui",
    "ConnectionErrorDialog",
]
