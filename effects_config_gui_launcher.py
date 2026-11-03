#!/usr/bin/env python3
"""
Launcher script for the Effects Configuration GUI.

This tool allows you to:
- Select or create visual effects configurations
- Map audio features to MoshPro effects
- Configure continuous mappings (smooth transitions)
- Configure event-driven effects (envelopes for onsets/beats)
- Manage multiple configurations

Usage:
    python effects_config_gui_launcher.py
"""

import sys
from pathlib import Path

# Add src to path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path.parent))

from src.gui.effects_config import launch_effects_config_gui


if __name__ == "__main__":
    print("=" * 60)
    print("Visual Effects Configuration Tool")
    print("=" * 60)
    print()
    print("This tool allows you to configure audio-to-MIDI mappings")
    print("for your visual effects in MoshPro.")
    print()
    print("Features:")
    print("  • Select or create configuration sets")
    print("  • Map audio features to MoshPro effects")
    print("  • Configure continuous value mappings")
    print("  • Configure event-driven pulse effects")
    print()
    print("Launching GUI...")
    print()
    
    try:
        launch_effects_config_gui()
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
