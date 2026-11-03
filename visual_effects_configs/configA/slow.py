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
from src.types import AudioDataMapping, EffectMapping, EventEnvelope

# Map audio data fields to possible effects
MAPPINGS = [
    # Hue cycle amount - controlled by overall amplitude
    # Maps 0.5-1.0 audio range to 64-127 MIDI range (half intensity minimum)
    AudioDataMapping(
        analysis_field="slow.overall_amplitude",
        possible_effects=[
            EffectMapping(
                min_value=0,
                max_value=1.0,
                midi_min=64,        # Output starts at 64 (half intensity)
                midi_max=127,       # Output ends at 127 (full intensity)
                effect=HUE_CYCLE_AMOUNT,
                randomness=0,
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
                midi_min=20,          # Output starts at 0 (no wobble)
                midi_max=89,        # Output ends at 127 (full wobble)
                effect=WOBBLE,
                randomness=0,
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
                randomness=0,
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
                midi_min=0,          # Output starts at 0 (no grain)
                midi_max=70,        # Output ends at 127 (full grain)
                effect=GRAIN,
                randomness=0.02,
            ),
        ],
    ),
]

# ============================================================================
# Event-based: Trigger envelope effects on discrete events (beat)
# ============================================================================
EVENT_ENVELOPES = [
    # RGB Shift pulse on beat detection
    # When a beat is detected, RGB_SHIFT sweeps from 0→127→0 over 100ms
    # This creates a visual "pulse" synchronized with the musical beat
    
    # EventEnvelope(
    #     event_type="beat",  # Triggered when beat_detected=True in audio events
    #     effect=RGB_SHIFT[0],  # The effect to control (first element from list)
    #     midi_min=0,         # Resting value (no shift)
    #     midi_max=50,       # Peak value (full shift)
    #     duration_ms=200,     # Total duration: 50ms attack + 50ms release
    # ),
]

# For backward compatibility with legacy EventTrigger-based code
TRIGGERS = []

