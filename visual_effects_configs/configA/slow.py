"""
Visual effects configuration - Slow features effects.

Slow features provide long-term context including:
- overall_amplitude: 0-1
- rms: 0-1
- peak: 0-1
- beat_detected: bool
- beat_confidence: 0-1
- estimated_bpm: float or null
- detected_key: string like "C", "F#m", or null
- key_confidence: 0-1
- spectral_density_low/mid/high: 0-1
"""

from src.types import AudioDataMapping, EffectMapping
from src.available_moshpro_effects import (
    AMPLITUDE_EFFECTS,
    RMS_LEVEL_EFFECTS,
    BEAT_DETECTION_EFFECTS,
    BEAT_CONFIDENCE_EFFECTS,
    SPECTRAL_BASS_EFFECTS,
    SPECTRAL_MID_EFFECTS,
    SPECTRAL_HIGH_EFFECTS,
)

# Map audio data fields to possible effects
MAPPINGS = [
    # Overall amplitude level controls via CC
    AudioDataMapping(
        analysis_field="slow.overall_amplitude",
        possible_effects=[
            EffectMapping(
                min_value=0.0,
                max_value=1.0,
                effect=AMPLITUDE_EFFECTS,
                randomness=0.02,
            ),
        ],
    ),
    # Beat detection triggers note
    AudioDataMapping(
        analysis_field="slow.beat_detected",
        possible_effects=[
            EffectMapping(
                min_value=0.0,
                max_value=1.0,
                effect=BEAT_DETECTION_EFFECTS,
                threshold=0.5,  # True/False threshold
                randomness=0.15,
            ),
        ],
    ),
    # Spectral density (bass) controls via CC
    AudioDataMapping(
        analysis_field="slow.spectral_density_low",
        possible_effects=[
            EffectMapping(
                min_value=0.0,
                max_value=1.0,
                effect=SPECTRAL_BASS_EFFECTS,
                randomness=0.02,
            ),
        ],
    ),
    # Spectral density (mid) controls via CC
    AudioDataMapping(
        analysis_field="slow.spectral_density_mid",
        possible_effects=[
            EffectMapping(
                min_value=0.0,
                max_value=1.0,
                effect=SPECTRAL_MID_EFFECTS,
                randomness=0.02,
            ),
        ],
    ),
    # Spectral density (high) controls via CC
    AudioDataMapping(
        analysis_field="slow.spectral_density_high",
        possible_effects=[
            EffectMapping(
                min_value=0.0,
                max_value=1.0,
                effect=SPECTRAL_HIGH_EFFECTS,
                randomness=0.02,
            ),
        ],
    ),
]

# For backward compatibility with legacy EventTrigger-based code
TRIGGERS = []
