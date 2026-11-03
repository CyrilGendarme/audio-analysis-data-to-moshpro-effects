"""MIDI port discovery helpers (no GUI dependencies)."""

import re
from typing import Optional

import mido


def get_midi_output_matching_regex(regex_pattern: str) -> Optional[str]:
    """Return the first MIDI output whose name matches ``regex_pattern`` (case-insensitive)."""
    pattern = re.compile(regex_pattern, re.IGNORECASE)
    for name in mido.get_output_names():
        if pattern.search(name):
            return name
    return None
