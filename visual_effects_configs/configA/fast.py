"""
Visual effects configuration - Fast features effects.

Fast features are updated at ~10Hz and include:
- onset_detected: bool
- onset_strength: 0-1
- is_percussive_peak: bool
- percussive_peak_strength: 0-1
- raw_energy: 0-1
"""

from src.types import AudioDataMapping, EffectMapping
from src.available_moshpro_effects import ONSET_EFFECTS, PERCUSSIVE_EFFECTS, ENERGY_EFFECTS

# Map audio data fields to possible effects
MAPPINGS = [
    # Onset strength fires when detected (with threshold)
    AudioDataMapping(
        analysis_field="fast.onset_strength",
        possible_effects=[
            EffectMapping(
                min_value=0.3,
                max_value=1.0,
                effect=ONSET_EFFECTS,
                threshold=0.3,  # Fire if onset_strength > 0.3
                randomness=0.1,  # 10% randomness
            ),
        ],
    ),
    
    # Percussive peak detection
    AudioDataMapping(
        analysis_field="fast.percussive_peak_strength",
        possible_effects=[
            EffectMapping(
                min_value=0.2,
                max_value=1.0,
                effect=PERCUSSIVE_EFFECTS,
                threshold=0.4,
                randomness=0.05,
            ),
        ],
    ),
    
    # Raw energy level controls via CC
    AudioDataMapping(
        analysis_field="fast.raw_energy",
        possible_effects=[
            EffectMapping(
                min_value=0.0,
                max_value=1.0,
                effect=ENERGY_EFFECTS,
                randomness=0.02,
            ),
        ],
    ),
]

# For backward compatibility with legacy EventTrigger-based code
TRIGGERS = []
