"""
Visual effects configuration for configA - Slow features effects.

Slow features provide long-term context including:
- overall_amplitude: 0-1
- average_energy: 0-1 (average across frequency bands)
- beat_detected: bool
- beat_confidence: 0-1
- spectral_density_low/mid/high: 0-1

configA mappings:
- HUE_CYCLE_AMOUNT_amount: controlled by average_energy (general intensity)
- wobble: controlled by average_energy (general intensity)
- posterize: controlled by spectral_density_mid (mid density)
- grain: controlled by spectral_density_high (high density)
- rgb_shift: on beat detection
"""

from src.effects.available import (GRAIN, HUE_CYCLE_AMOUNT, POSTERIZE,
                                   RGB_SHIFT, WOBBLE)
from src.types import AudioDataMapping, EffectMapping

# Map audio data fields to possible effects
MAPPINGS = [
    # Hue cycle amount - controlled by general intensity (average energy)
    AudioDataMapping(
        analysis_field="slow.average_energy",
        possible_effects=[
            EffectMapping(
                min_value=0.0,
                max_value=1.0,
                effect=HUE_CYCLE_AMOUNT,
                randomness=0.02,
            ),
        ],
    ),
    
    # Wobble - controlled by average energy (general intensity)
    AudioDataMapping(
        analysis_field="slow.average_energy",
        possible_effects=[
            EffectMapping(
                min_value=0.0,
                max_value=1.0,
                effect=WOBBLE,
                randomness=0.02,
            ),
        ],
    ),
    
    # Posterize - controlled by mid density (spectral_density_mid)
    AudioDataMapping(
        analysis_field="slow.spectral_density_mid",
        possible_effects=[
            EffectMapping(
                min_value=0.0,
                max_value=1.0,
                effect=POSTERIZE,
                randomness=0.02,
            ),
        ],
    ),
    
    # Grain - controlled by high density (spectral_density_high)
    AudioDataMapping(
        analysis_field="slow.spectral_density_high",
        possible_effects=[
            EffectMapping(
                min_value=0.0,
                max_value=1.0,
                effect=GRAIN,
                randomness=0.02,
            ),
        ],
    ),
    
    # RGB Shift - on beat detection
    AudioDataMapping(
        analysis_field="slow.beat_detected",
        possible_effects=[
            EffectMapping(
                min_value=0.0,
                max_value=1.0,
                effect=RGB_SHIFT,
                threshold=0.5,  # Fire on beat detected (boolean)
                randomness=0.1,
            ),
        ],
    ),
]

# For backward compatibility with legacy EventTrigger-based code
TRIGGERS = []

