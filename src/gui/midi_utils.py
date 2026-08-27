"""
Helper utilities for MIDI GUI configuration.

Functions for loading effects, MIDI utilities, and parameter helpers.
"""

import re
from typing import Dict, List, Optional, Tuple

import mido

from ..effects import available as available_moshpro_effects
from ..effects import get_all_channel_code_pairs
from ..types import MoshProEffect


def get_midi_output_matching_regex(regex_pattern: str) -> Optional[str]:
    """Find a MIDI output port name matching the given regex pattern."""
    output_names = mido.get_output_names()
    pattern = re.compile(regex_pattern, re.IGNORECASE)
    for name in output_names:
        if pattern.search(name):
            return name
    return None


def load_moshpro_effects() -> Dict[str, MoshProEffect]:
    """
    Discover all MoshProEffect definitions from available_moshpro_effects.py.
    
    Returns:
        Dictionary mapping the Python constant name to MoshProEffect.
    """
    effects: Dict[str, MoshProEffect] = {}
    for name in dir(available_moshpro_effects):
        if not name.isupper():
            continue
        value = getattr(available_moshpro_effects, name)
        if not isinstance(value, list):
            continue
        for effect in value:
            if isinstance(effect, MoshProEffect):
                effects[name] = effect
                break
    return effects


def get_effect_names(effects: Dict[str, MoshProEffect]) -> List[str]:
    """Get list of effect names from effects dictionary."""
    return [effect.effect_name for effect in effects.values()]


def get_effect_parameters(effect: MoshProEffect) -> Dict[str, Tuple[int, int]]:
    """
    Get parameter ranges for an effect.
    
    Returns:
        Dictionary mapping parameter name to (min, max) values.
    """
    params = {}
    if hasattr(effect, 'parameters') and effect.parameters:
        for param_name, param_range in effect.parameters.items():
            params[param_name] = param_range
    return params
