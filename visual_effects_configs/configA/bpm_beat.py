"""
Visual effects configuration - BPM beat effects.

BPM features include:
- bpm_consensus.bpm: float or null (estimated BPM from consensus)
- bpm_consensus.confidence: 0-1 (confidence in BPM estimate)
- Individual method estimates in bpm_estimates dict
"""

from src.types import AudioDataMapping, EffectMapping, MoshProEffect

from src.available_moshpro_effects import (
    TEMPO_SYNC_CC_EFFECTS,
    TEMPO_CONFIDENCE_EFFECTS,
    BPM_VALUE_EFFECTS,
    BPM_CONFIDENCE_EFFECTS,
    TEMPO_SYNC_EFFECTS,
    TEMPO_CONFIDENCE_EFFECTS,
)

# Map audio data fields to possible effects
MAPPINGS = [
    # BPM value controls tempo via CC
    AudioDataMapping(
        analysis_field="bpm_consensus.bpm",
        possible_effects=[
            EffectMapping(
                min_value=60.0,
                max_value=200.0,
                effect=BPM_VALUE_EFFECTS,
                randomness=0.02,
            ),
            EffectMapping(
                min_value=60.0,
                max_value=200.0,
                effect=TEMPO_SYNC_EFFECTS,
                randomness=0.02,
            ),
        ],
    ),
    
]
