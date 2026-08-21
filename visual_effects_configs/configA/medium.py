"""
Visual effects configuration - Medium features effects.

Medium features are updated at mid-term intervals and include:
- bass_energy: 0-1 (20-250Hz)
- mid_energy: 0-1 (250-4000Hz)
- high_energy: 0-1 (4000-20000Hz)
- bass_energy_delta: change in bass
- overall_energy_delta: change in overall energy
"""

from src.types import AudioDataMapping, EffectMapping
from src.available_moshpro_effects import (
    BASS_ENERGY_EFFECTS,
    MID_ENERGY_EFFECTS,
    HIGH_ENERGY_EFFECTS,
    BASS_INCREASE_EFFECTS,
)

# Map audio data fields to possible effects
MAPPINGS = [
    # Bass energy level controls via CC
    AudioDataMapping(
        analysis_field="medium.bass_energy",
        possible_effects=[
            EffectMapping(
                min_value=0.0,
                max_value=1.0,
                effect=BASS_ENERGY_EFFECTS,
                randomness=0.03,
            ),
        ],
    ),
    # Mid-range energy level controls via CC
    AudioDataMapping(
        analysis_field="medium.mid_energy",
        possible_effects=[
            EffectMapping(
                min_value=0.0,
                max_value=1.0,
                effect=MID_ENERGY_EFFECTS,
                randomness=0.03,
            ),
        ],
    ),
    # High-frequency energy level controls via CC
    AudioDataMapping(
        analysis_field="medium.high_energy",
        possible_effects=[
            EffectMapping(
                min_value=0.0,
                max_value=1.0,
                effect=HIGH_ENERGY_EFFECTS,
                randomness=0.03,
            ),
        ],
    ),
    # Bass energy change (delta) triggers note
    AudioDataMapping(
        analysis_field="medium.bass_energy_delta",
        possible_effects=[
            EffectMapping(
                min_value=-0.2,
                max_value=0.2,
                effect=BASS_INCREASE_EFFECTS,
                threshold=0.05,  # Fire if delta > 0.05
                randomness=0.1,
            ),
        ],
    ),
]
